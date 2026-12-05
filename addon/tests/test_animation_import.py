# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 The Halo Archive
"""
Tests of the animation importer. They need Blender's own modules, so run them inside Blender:

    blender -b --factory-startup --python-exit-code 1 --python addon/tests/test_animation_import.py

What the importer should produce is worked out here without it, and keyed the plain way (one `keyframe_insert` a
property a frame). The importer's curves have to match those: the same keys, handles and interpolation, the same values
between the keys, and the same posed bones. It also has to get there much faster than that plain way does.
"""

import importlib
import random
import sys
import time
import types
import unittest
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SOURCE = Path(__file__).resolve().parents[1] / "src"


def _load(name: str):
    # The importer's own modules only: the add-on's packages would register all of it, native parts included
    parts = ["ekur_under_test", *name.split(".")]
    for depth in range(1, len(parts)):
        package = ".".join(parts[:depth])
        if package not in sys.modules:
            module = types.ModuleType(package)
            module.__path__ = [str(SOURCE.joinpath(*parts[1:depth]))]
            sys.modules[package] = module
    return importlib.import_module(".".join(parts))


importer = _load("model.importer.animation.importer")
anim_data = _load("model.importer.animation.anim_data")

PROPERTIES = ("location", "rotation_quaternion", "scale")


def _scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def _layer() -> bpy.types.ViewLayer:
    layer = bpy.context.view_layer
    assert layer is not None
    return layer


def make_armature(bones: list[tuple[str, str | None]]) -> bpy.types.Object:
    """An armature whose bones sit and roll differently from one another, so a mistake in the rest pose shows."""
    data = bpy.data.armatures.new("rig")
    armature = bpy.data.objects.new("rig", data)
    _scene().collection.objects.link(armature)
    _layer().objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for index, (name, parent) in enumerate(bones):
        bone = data.edit_bones.new(name)
        head = Vector((0.3 * index, 0.1 * index * index, 0.5 * index))
        bone.head = head
        bone.tail = head + Vector((0.2, 0.3 + 0.05 * index, 0.4))
        bone.roll = 0.37 * index
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return armature


def make_node(name: str, first_child: int = -1, next_sibling: int = -1):
    node = anim_data.AnimationNode()
    node.name, node.first_child, node.next_sibling = name, first_child, next_sibling
    return node


def make_animation(nodes: list, frames: int, seed: int = 7):
    """A different transform for every node on every frame, the same ones for the same seed."""
    chance = random.Random(seed)
    animation = anim_data.AnimationData()
    animation.nodes, animation.node_count, animation.total_frames = nodes, len(nodes), frames
    for _ in range(frames):
        frame = anim_data.AnimationFrame(len(nodes))
        for _ in nodes:
            transform = anim_data.AnimationTransform()
            turn = Euler((chance.uniform(-1, 1), chance.uniform(-1, 1), chance.uniform(-1, 1))).to_quaternion()
            _set(transform.position, x=chance.uniform(-1, 1), y=chance.uniform(-1, 1), z=chance.uniform(-1, 1))
            # The importer reads a rotation's four numbers as Blender's w, x, y, z
            _set(transform.rotation, x=turn.w, y=turn.x, z=turn.y, w=turn.z)
            transform.scale = chance.uniform(0.8, 1.2)
            frame.transforms.append(transform)
        animation.frames.append(frame)
    return animation


def _set(vector, **parts):
    for name, value in parts.items():
        setattr(vector, name, value)


def expected_values(armature: bpy.types.Object, animation) -> dict[str, list[tuple]]:
    """
    What each bone should be keyed with, frame by frame. A node's transform is relative to its parent node, and so is a
    pose bone's to its parent bone once the rest pose between the two is taken off. Of two nodes naming one bone, the
    later one counts.
    """
    bones = {bone.name.lower(): bone for bone in armature.data.bones}  # ty: ignore[unresolved-attribute]
    values: dict[str, list[tuple]] = {}
    for node_index, node in enumerate(animation.nodes):
        bone = bones.get(node.name.lower())
        if bone is None:
            continue
        rest = bone.parent.matrix_local.inverted() @ bone.matrix_local if bone.parent else bone.matrix_local
        frames = []
        for frame in animation.frames:
            t = frame.transforms[node_index]
            local = Matrix.LocRotScale(t.position.vector.to_tuple(), Quaternion(t.rotation.vector), (t.scale,) * 3)
            frames.append(tuple(tuple(part) for part in (rest.inverted() @ local).decompose()))  # ty: ignore[invalid-argument-type]
        values[bone.name] = frames
    return values


def key_the_plain_way(armature: bpy.types.Object, values: dict[str, list[tuple]], name: str):
    action = bpy.data.actions.new(name)
    armature.animation_data_create().action = action
    for frame_index in range(max((len(frames) for frames in values.values()), default=0)):
        for bone_name, frames in values.items():
            bone = armature.pose.bones[bone_name]  # ty: ignore[unresolved-attribute]
            bone.rotation_mode = "QUATERNION"
            for prop, value in zip(PROPERTIES, frames[frame_index]):
                setattr(bone, prop, value)
                bone.keyframe_insert(prop, frame=frame_index + 1, group=bone_name)
    return action


def curves(action) -> dict[tuple[str, int], bpy.types.FCurve]:
    found = {}
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    found[(curve.data_path, curve.array_index)] = curve
    return found


def posed(armature: bpy.types.Object, action, frame: float) -> dict[str, list[float]]:
    """Every bone's matrix with the action playing at a frame."""
    animation = armature.animation_data_create()
    animation.action = action
    animation.action_slot = action.slots[0]
    _scene().frame_set(int(frame), subframe=frame - int(frame))
    _layer().update()
    return {bone.name: [x for row in bone.matrix for x in row] for bone in armature.pose.bones}  # ty: ignore[unresolved-attribute]


# Bones parented three deep, one beside them, and one the animation says nothing about
BONES: list[tuple[str, str | None]] = [("Root", None), ("Spine", "Root"), ("Head", "Spine"), ("Hand", "Spine"), ("Idle", "Root")]


def animation_nodes():
    # Names differ in case from the bones', and one node has no bone at all
    return [
        make_node("root", first_child=1),
        make_node("SPINE", first_child=2),
        make_node("head", next_sibling=3),
        make_node("hand", next_sibling=4),
        make_node("no_such_bone"),
    ]


class ImportAnimation(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def assert_same_animation(self, nodes: list, frames: int):
        armature = make_armature(BONES)
        animation = make_animation(nodes, frames)
        plain = key_the_plain_way(armature, expected_values(armature, animation), "plain")
        imported = importer.import_animation(armature, animation, "imported")
        assert imported is not None

        want, got = curves(plain), curves(imported)
        self.assertEqual(sorted(got), sorted(want), "the same properties of the same bones are animated")
        for key, expected in want.items():
            curve = got[key]
            assert curve.group is not None and expected.group is not None
            self.assertEqual(curve.group.name, expected.group.name, key)
            self.assertEqual(curve.extrapolation, expected.extrapolation, key)
            self.assertEqual(len(curve.keyframe_points), len(expected.keyframe_points), key)
            for point, other in zip(curve.keyframe_points, expected.keyframe_points):
                self.assertEqual(point.interpolation, other.interpolation, key)
                self.assertEqual((point.handle_left_type, point.handle_right_type), (other.handle_left_type, other.handle_right_type), key)
                for mine, theirs in ((point.co, other.co), (point.handle_left, other.handle_left), (point.handle_right, other.handle_right)):
                    self.assert_close(tuple(mine), tuple(theirs), key)  # ty: ignore[invalid-argument-type]
            # Between the keys too, and a little before the first and after the last
            for quarter in range(0, 4 * (frames + 1) + 1):
                self.assert_close((curve.evaluate(quarter / 4),), (expected.evaluate(quarter / 4),), (key, quarter / 4))

        for frame in (1, 1.5, (frames + 1) / 2, frames - 0.25, frames):
            if frame < 1:
                continue
            mine, theirs = posed(armature, imported, frame), posed(armature, plain, frame)
            for bone in theirs:
                self.assert_close(tuple(mine[bone]), tuple(theirs[bone]), (bone, frame), places=4)

    def assert_close(self, mine: tuple, theirs: tuple, where, places: int = 5):
        for a, b in zip(mine, theirs, strict=True):
            self.assertAlmostEqual(a, b, places=places, msg=str(where))

    def test_the_animation_is_the_one_keying_frame_by_frame_gives(self):
        self.assert_same_animation(animation_nodes(), frames=40)

    def test_a_single_frame(self):
        self.assert_same_animation(animation_nodes(), frames=1)

    def test_two_nodes_naming_one_bone_leave_the_later_ones_keys(self):
        nodes = [*animation_nodes()[:4], make_node("Hand")]
        nodes[3].next_sibling = 4
        self.assert_same_animation(nodes, frames=12)

    def test_the_action_spans_the_animations_frames_and_the_bones_turn_by_quaternion(self):
        armature = make_armature(BONES)
        action = importer.import_animation(armature, make_animation(animation_nodes(), 25), "span")
        assert action is not None
        self.assertEqual((action.frame_start, action.frame_end), (1, 25))
        assert armature.animation_data is not None
        self.assertIs(armature.animation_data.action, action)
        self.assertEqual({armature.pose.bones[n].rotation_mode for n in ("Root", "Spine", "Head", "Hand")}, {"QUATERNION"})  # ty: ignore[unresolved-attribute]
        self.assertFalse(any("Idle" in path for path, _ in curves(action)), "a bone no node names is not animated")

    def test_the_rig_is_left_in_the_first_frames_pose(self):
        # The one thing that is different from keying frame by frame, which leaves the last frame's
        armature = make_armature(BONES)
        animation = make_animation(animation_nodes(), 10)
        first = expected_values(armature, animation)["Head"][0]
        importer.import_animation(armature, animation, "rest")
        head = armature.pose.bones["Head"]  # ty: ignore[unresolved-attribute]
        self.assert_close(tuple(head.location), first[0], "location")  # ty: ignore[invalid-argument-type]
        self.assert_close(tuple(head.rotation_quaternion), first[1], "rotation")  # ty: ignore[invalid-argument-type]

    def test_a_long_animation_imports_far_faster_than_keying_frame_by_frame(self):
        names = [f"bone_{i}" for i in range(30)]
        bones: list[tuple[str, str | None]] = [(name, names[i - 1] if i else None) for i, name in enumerate(names)]
        nodes = [make_node(name, first_child=i + 1 if i + 1 < len(names) else -1) for i, name in enumerate(names)]
        armature = make_armature(bones)
        animation = make_animation(nodes, 600)
        values = expected_values(armature, animation)

        started = time.perf_counter()
        key_the_plain_way(armature, values, "plain")
        plain = time.perf_counter() - started
        started = time.perf_counter()
        importer.import_animation(armature, animation, "imported")
        imported = time.perf_counter() - started

        print(f"\n30 bones, 600 frames: keyed frame by frame {plain:.2f} s, imported {imported:.2f} s ({plain / imported:.0f}x)")
        # Far more than this in practice; a low bar so a busy machine does not fail it
        self.assertLess(imported * 3, plain)


if __name__ == "__main__":
    outcome = unittest.main(argv=["test_animation_import"], exit=False, verbosity=2).result
    if not outcome.wasSuccessful():
        sys.exit(1)
