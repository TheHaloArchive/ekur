# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 The Halo Archive
from bpy.types import Armature
import bpy
from mathutils import Quaternion, Matrix

from .anim_data import AnimationData, AnimationNode


def _get_data_bone(armature: bpy.types.Object, node_name: str):
    if type(armature.data) is Armature:
        for bone in armature.data.bones:
            if bone.name.lower() == node_name.lower():
                return bone
    return None


def _get_pose_bone(armature: bpy.types.Object, node_name: str):
    if type(armature.data) is Armature:
        for bone in armature.pose.bones:  # ty: ignore[unresolved-attribute]
            if bone.name.lower() == node_name.lower():
                return bone
    return None


def _derive_parent_indices_from_child_sibling(nodes: list[AnimationNode]) -> list[int]:
    parent_index = [-1] * len(nodes)

    for node_idx, node in enumerate(nodes):
        child_idx = node.first_child
        if child_idx == -1 or child_idx < 0 or child_idx >= len(nodes):
            continue

        current = child_idx
        visited = set()

        while current != -1:
            if current in visited:
                break
            visited.add(current)

            parent_index[current] = node_idx

            sibling_idx = nodes[current].next_sibling
            if sibling_idx < -1 or sibling_idx >= len(nodes):
                break
            current = sibling_idx

    return parent_index


def _write_curves(
    action: bpy.types.Action,
    armature: bpy.types.Object,
    pose_bone: bpy.types.PoseBone,
    values: dict[str, list[tuple[float, ...]]],
):
    """Keys a bone's properties from frame 1 on, and leaves the bone in the first frame's pose."""
    pose_bone.rotation_mode = "QUATERNION"
    for prop, frames in values.items():
        if not frames:
            continue
        setattr(pose_bone, prop, frames[0])
        data_path = pose_bone.path_from_id(prop)
        for index in range(len(frames[0])):
            curve = action.fcurve_ensure_for_datablock(
                armature, data_path, index=index, group_name=pose_bone.name
            )
            curve.keyframe_points.add(len(frames))
            co = [0.0] * (2 * len(frames))
            co[0::2] = range(1, len(frames) + 1)
            co[1::2] = [frame[index] for frame in frames]
            curve.keyframe_points.foreach_set("co", co)
            curve.update()
            if len(frames) == 1:
                # Blender works a key's handles out from its neighbours and leaves a lone key's unset: put them
                # level, a frame either side, where keyframe_insert has them
                point = curve.keyframe_points[0]
                point.handle_left = (0.0, frames[0][index])  # ty: ignore[invalid-assignment]
                point.handle_right = (2.0, frames[0][index])  # ty: ignore[invalid-assignment]


def import_animation(
    armature: bpy.types.Object,
    animation_data: AnimationData,
    action_name: str,
) -> bpy.types.Action | None:
    parent_index = _derive_parent_indices_from_child_sibling(animation_data.nodes)

    bone_map: dict[int, bpy.types.PoseBone] = {}
    local_rest: dict[int, Matrix] = {}

    for node_idx, node in enumerate(animation_data.nodes):
        pose_bone = _get_pose_bone(armature, node.name)
        if pose_bone is None:
            continue

        bone_map[node_idx] = pose_bone

        data_bone = _get_data_bone(armature, pose_bone.name)
        if data_bone is None:
            continue

        local_matrix = data_bone.matrix_local
        if data_bone.parent:
            local_matrix = data_bone.parent.matrix_local.inverted() @ data_bone.matrix_local

        local_rest[node_idx] = local_matrix

    action = bpy.data.actions.new(action_name)
    armature.animation_data_create()
    if armature.animation_data:
        armature.animation_data.action = action

    # Each bone's values over every frame, by property. They are written a curve at a time at the end:
    # keyframe_insert takes longer with every key a curve already has, minutes for a long animation.
    keys: dict[str, tuple[bpy.types.PoseBone, dict[str, list[tuple[float, ...]]]]] = {
        pose_bone.name: (pose_bone, {"location": [], "rotation_quaternion": [], "scale": []})
        for pose_bone in bone_map.values()
    }

    for frame_index in range(animation_data.total_frames):
        frame_data = animation_data.frames[frame_index]

        absolute_frame: list[Matrix | None] = [None] * animation_data.node_count
        for node_idx in range(animation_data.node_count):
            t = frame_data.transforms[node_idx]
            local_matrix = Matrix.LocRotScale(
                t.position.vector.to_tuple(),
                Quaternion(t.rotation.vector),
                (t.scale, t.scale, t.scale),
            )

            p_idx = parent_index[node_idx]
            if p_idx != -1 and absolute_frame[p_idx] is not None:
                absolute_frame[node_idx] = absolute_frame[p_idx] @ local_matrix  # ty: ignore[unsupported-operator]
            else:
                absolute_frame[node_idx] = local_matrix

        for node_idx, pose_bone in bone_map.items():
            transform_matrix = absolute_frame[node_idx]

            p_idx = parent_index[node_idx]
            if p_idx != -1 and absolute_frame[p_idx] is not None:
                transform_matrix = absolute_frame[p_idx].inverted() @ transform_matrix  # ty: ignore[unsupported-operator, unresolved-attribute]

            rest_local = local_rest.get(node_idx)
            if rest_local is not None:
                transform_matrix = rest_local.inverted() @ transform_matrix  # ty: ignore[unsupported-operator]

            loc, rot_quat, scl = transform_matrix.decompose()  # ty: ignore[unresolved-attribute]

            values = keys[pose_bone.name][1]
            # Two nodes of one bone: the later one wins
            for prop, value in (("location", loc), ("rotation_quaternion", rot_quat), ("scale", scl)):
                del values[prop][frame_index:]
                values[prop].append(tuple(value))  # ty: ignore[invalid-argument-type]

    if action:
        for pose_bone, values in keys.values():
            _write_curves(action, armature, pose_bone, values)
        action.frame_start = 1
        action.frame_end = animation_data.total_frames
    return action
