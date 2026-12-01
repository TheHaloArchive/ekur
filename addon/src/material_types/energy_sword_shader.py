# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 The Halo Archive
"""The energy sword blade (shader 1273268522), rebuilt from the game's forward pixel shader.

Two flowmapped energy layers and the blade's own edge are looked up in a palette, glow at the material's emissive
strength and are alpha blended with an alpha built from the same masks. The math runs in the game's UV space: Ekur
imports V flipped (1 - v), so V is flipped back before it and again when sampling. Time is the scene frame / 24, so the
blade flows when the scene plays and holds still in a single-frame render.
"""
import logging
from typing import cast

import bpy
from bpy.types import (
    Driver,
    FCurve,
    Material,
    Node,
    NodeSocket,
    ShaderNodeBsdfTransparent,
    ShaderNodeCombineXYZ,
    ShaderNodeEmission,
    ShaderNodeMath,
    ShaderNodeMixShader,
    ShaderNodeOutputMaterial,
    ShaderNodeSeparateXYZ,
    ShaderNodeTexImage,
    ShaderNodeTree,
    ShaderNodeUVMap,
    ShaderNodeValue,
)

from ..json_definitions import CommonMaterial, EnergySwordInfo
from ..utils import create_link, create_node, read_texture

__all__ = ["EnergySwordShader"]

Socket = NodeSocket | float | int

# Sword_Fade_Control of a lit sword
LIT = 0.0
# The game scales the blade's HDR glow by its camera exposure, which no material holds: chosen against in-game
# screenshots, under the Khronos PBR Neutral view transform
EXPOSURE = 0.1
# The game scales the blade's alpha by a day and night factor, from noonExposureMult (1) in bright scenes to
# midnightExposureMult (0.4) in dark ones, set live from the scene's exposure: chosen against in-game screenshots
DAY_NIGHT = 0.6


# A node's sockets, read through the base node: the stubs type a particular node's own sockets as
# possibly missing
def _in(node: Node, index: int) -> NodeSocket:
    return node.inputs[index]


def _out(node: Node, index: int = 0) -> NodeSocket:
    return node.outputs[index]


class EnergySwordShader:
    def __init__(self, material: CommonMaterial, tree: ShaderNodeTree) -> None:
        self.material: CommonMaterial = material
        self.tree: ShaderNodeTree = tree
        self.x: float = -2000.0
        info = material.get("energy_sword")
        if not info:
            logging.warning("Energy sword material has no energy_sword key, this shouldn't happen!")
            return
        self.info: EnergySwordInfo = info
        self._build()
        owner: Material | None = next((m for m in bpy.data.materials if m.node_tree == tree), None)
        if owner is not None:
            # Eevee: blend, and let the blade show what is behind it
            owner.surface_render_method = "BLENDED"
            owner.use_transparency_overlap = True

    # Node helpers: each returns an output socket, so the network reads like the shader
    def _place(self, node: Node) -> Node:
        node.location = (self.x, len(self.tree.nodes) * -12.0 % 1200)
        self.x += 20.0
        return node

    def _link(self, socket: Socket, target: NodeSocket) -> None:
        if isinstance(socket, (int, float)):
            target.default_value = socket  # ty: ignore[unresolved-attribute]
        else:
            _ = self.tree.links.new(socket, target)

    def _math(self, op: str, a: Socket, b: Socket = 0.0, c: Socket = 0.0, clamp: bool = False) -> NodeSocket:
        """a op b; MULTIPLY_ADD is a * b + c."""
        node = cast(ShaderNodeMath, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeMath)))
        node.operation = op  # ty: ignore[invalid-assignment]
        node.use_clamp = clamp
        self._link(a, _in(node, 0))
        self._link(b, _in(node, 1))
        self._link(c, _in(node, 2))
        return _out(node)

    def _value(self, value: float) -> NodeSocket:
        node = cast(ShaderNodeValue, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeValue)))
        _out(node).default_value = value  # ty: ignore[unresolved-attribute]
        return _out(node)

    def _time(self) -> NodeSocket:
        node = cast(ShaderNodeValue, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeValue)))
        node.label = "Time (s)"
        curve = cast(FCurve, _out(node).driver_add("default_value"))
        driver = cast(Driver, curve.driver)
        driver.type = "SCRIPTED"
        driver.expression = "frame / 24"
        return _out(node)

    def _sample(self, texture: str, u: Socket, v: Socket, transform: list[float], data: bool = True, clamp: bool = False) -> NodeSocket:
        """The texture at game UV (u, v) after its transform (scale u, scale v, offset u, offset v): its color socket."""
        bitmap = self.material["textures"].get(texture)
        tu = self._math("MULTIPLY_ADD", u, transform[0], transform[2])
        tv = self._math("MULTIPLY_ADD", v, transform[1], transform[3])
        xyz = cast(ShaderNodeCombineXYZ, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeCombineXYZ)))
        self._link(tu, _in(xyz, 0))
        self._link(self._math("SUBTRACT", 1.0, tv), _in(xyz, 1))
        image = cast(ShaderNodeTexImage, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeTexImage)))
        image.hide = True
        image.label = texture
        image.extension = "EXTEND" if clamp else "REPEAT"
        if bitmap is not None:
            image.image = read_texture(str(bitmap))
            if image.image is not None:
                # read_texture marks every image Non-Color: a colour texture (the palette) is sRGB, as the game reads it
                space = "Non-Color" if data else "sRGB"
                image.image.colorspace_settings.name = space  # ty: ignore[invalid-assignment]
        _ = self.tree.links.new(_out(xyz), _in(image, 0))
        return _out(image)

    def _split(self, color: NodeSocket) -> NodeSocket:
        node = cast(ShaderNodeSeparateXYZ, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeSeparateXYZ)))
        _ = self.tree.links.new(color, _in(node, 0))
        return _out(node)

    def _channels(self, color: NodeSocket) -> tuple[NodeSocket, NodeSocket, NodeSocket]:
        node = cast(ShaderNodeSeparateXYZ, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeSeparateXYZ)))
        _ = self.tree.links.new(color, _in(node, 0))
        return _out(node, 0), _out(node, 1), _out(node, 2)

    def _alpha_of(self, color: NodeSocket) -> NodeSocket:
        return _out(cast(Node, color.node), 1)  # the image node's Alpha

    def _energy(self, texture: str, u: Socket, v: Socket, flow: tuple[Socket, Socket], phases: tuple[Socket, Socket, Socket], transform: list[float], power: float) -> NodeSocket:
        """One energy layer: the texture flowed by two phases half a cycle apart, cross-faded, then raised to power."""
        p0, p1, blend = phases
        at_p1 = self._split(self._sample(texture, self._math("MULTIPLY_ADD", flow[0], p1, u), self._math("MULTIPLY_ADD", flow[1], p1, v), transform))
        at_p0 = self._split(self._sample(texture, self._math("MULTIPLY_ADD", flow[0], p0, u), self._math("MULTIPLY_ADD", flow[1], p0, v), transform))
        mixed = self._math("MULTIPLY_ADD", self._math("SUBTRACT", at_p1, at_p0), blend, at_p0)
        return self._math("POWER", mixed, power)

    def _build(self) -> None:
        s = self.info
        uv = cast(ShaderNodeUVMap, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeUVMap)))
        u, v_blender, _ = self._channels(_out(uv))
        v = self._math("SUBTRACT", 1.0, v_blender)  # game V
        t = self._time()

        # Distortion
        scroll = self._math("MULTIPLY", s["uv_distort_speed"], t)
        dist = self._sample("UvDistort", self._math("ADD", u, scroll), self._math("ADD", v, scroll), s["uv_distort_transform"])
        dx, dy, _ = self._channels(dist)
        dist_u = self._math("MULTIPLY_ADD", dx, 2.0, self._math("SUBTRACT", u, 1.0))
        dist_v = self._math("MULTIPLY_ADD", dy, 2.0, self._math("SUBTRACT", v, 1.0))

        # Two-phase flowmap
        cycle = self._math("MULTIPLY", s["flowmap_speed"], t)
        p0 = self._math("FRACT", cycle)
        p1 = self._math("FRACT", self._math("ADD", cycle, 0.5))
        blend = self._math("ABSOLUTE", self._math("MULTIPLY_ADD", p0, 2.0, -1.0))
        flow_v = self._math("SUBTRACT", 1.0, v) if s["flip_flow_v"] else v
        fx, fy, _ = self._channels(self._sample("Flowmap", u, flow_v, s["flowmap_transform"]))
        offset = self._math("MULTIPLY", s["offsetmap_strength"], self._split(self._sample("FlowmapOffset", u, v, s["flowmap_offset_transform"])))
        flow_x = self._math("MULTIPLY", self._math("ADD", self._math("SUBTRACT", 1.0, fx), offset), s["flowmap_strength"])
        flow_y = self._math("MULTIPLY", self._math("ADD", fy, offset), s["flowmap_strength"])

        # Alpha masks: x rim, y reveal mask, z body, w reveal threshold
        alpha_v = self._math("SUBTRACT", 1.0, v) if s["flip_alpha_v"] else v
        mask = self._sample("AlphaMap", self._math("MULTIPLY_ADD", s["alpha_dist_strength"], dist_u, u), self._math("MULTIPLY_ADD", s["alpha_dist_strength"], dist_v, alpha_v), s["tex_alpha_transform"])
        rim, reveal_mask, body_mask = self._channels(mask)
        threshold = self._alpha_of(mask)
        rim_undistorted = self._split(self._sample("AlphaMap", u, alpha_v, s["tex_alpha_transform"]))

        # Reveal: the game drives Sword_Fade_Control from 1 (out) to 0 (lit) as the sword turns on, sweeping a bright line
        # up the blade; the material holds the resting 1. A held sword is lit.
        fade = s["sword_idle_override"] + LIT
        reveal = self._math("SUBTRACT", threshold, fade, c=0.0, clamp=True)
        gradient_at = self._math("SUBTRACT", self._math("ADD", self._math("ADD", u, 0.5), reveal), min(max((fade + 1.0) / 2.0, 0.0), 1.0))
        gradient = self._sample("RevealGradient", gradient_at, gradient_at, s["reveal_edge_gradient_transform"], clamp=True)
        gx, gy, gz = self._channels(gradient)

        # Energy layers
        phases = (p0, p1, blend)
        flow = (flow_x, flow_y)
        u1 = self._math("ADD", self._math("MULTIPLY_ADD", s["tex_01_uv_dist"], dist_u, u), self._math("MULTIPLY", s["tex_01_uv_speed"], t))
        v1 = self._math("ADD", self._math("MULTIPLY_ADD", s["tex_01_uv_dist"], dist_v, v), self._math("MULTIPLY", s["tex_01_uv_speed"], t))
        e1 = self._energy("EnergyLayer1", u1, v1, flow, phases, s["tex_01_transform"], s["tex_01_power"])
        u2 = self._math("ADD", self._math("MULTIPLY_ADD", s["tex_02_uv_dist"], dist_u, u), self._math("MULTIPLY", s["tex_02_uv_speed"], t))
        v2 = self._math("ADD", self._math("MULTIPLY_ADD", s["tex_02_uv_dist"], dist_v, v), self._math("MULTIPLY", s["tex_02_uv_speed"], t))
        e2 = self._energy("EnergyLayer2", u2, v2, flow, phases, s["tex_02_transform"], s["tex_02_power"])
        edge = self._math("MULTIPLY", s["edge_intensity"], rim)
        body = self._math("MULTIPLY", s["base_intensity"], body_mask)
        energy = self._math("ADD", self._math("MULTIPLY", s["master_edges_intensity"], rim_undistorted), self._math("ADD", self._math("MULTIPLY", edge, e1), self._math("MULTIPLY", body, e2)))

        # Colour: the palette at the energy, plus the reveal edge
        palette = self._sample("Palette", self._math("MULTIPLY", energy, 0.5, c=0.0, clamp=True), s["palette_v_coord"], s["palette_transform"], data=False, clamp=True)
        r4 = self._math("MULTIPLY", self._math("POWER", self._math("ADD", gx, gz), 4.0), reveal_mask)
        reveal_edge = self._math("MULTIPLY", self._math("MULTIPLY", r4, reveal), s["reveal_edge_intensity"])
        hue = s["palette_hue"]
        glow = s["reveal_edge_grad_color"]
        pr, pg, pb = self._channels(palette)
        rgb = cast(ShaderNodeCombineXYZ, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeCombineXYZ)))
        for i, channel in enumerate((pr, pg, pb)):
            self._link(self._math("MULTIPLY_ADD", reveal_edge, glow[i], self._math("MULTIPLY", channel, hue[i])), _in(rgb, i))

        # Alpha
        alpha = self._math("MULTIPLY", self._math("MULTIPLY", self._math("MULTIPLY", self._math("ADD", r4, reveal), gy), self._math("ADD", self._math("ADD", body, edge), reveal_edge)), 1.0, c=0.0, clamp=True)
        alpha = self._math("MULTIPLY", alpha, DAY_NIGHT * s["alpha_multiplier"], c=0.0, clamp=True)

        emission = cast(ShaderNodeEmission, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeEmission)))
        _ = self.tree.links.new(_out(rgb), _in(emission, 0))
        strength = s["emissive_strength"] * EXPOSURE
        _in(emission, 1).default_value = strength  # ty: ignore[unresolved-attribute]
        transparent = cast(ShaderNodeBsdfTransparent, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeBsdfTransparent)))
        mix = cast(ShaderNodeMixShader, self._place(create_node(self.tree.nodes, 0, 0, ShaderNodeMixShader)))
        self._link(alpha, _in(mix, 0))
        _ = self.tree.links.new(_out(transparent), _in(mix, 1))
        _ = self.tree.links.new(_out(emission), _in(mix, 2))
        output = create_node(self.tree.nodes, self.x + 200, 0, ShaderNodeOutputMaterial)
        _ = create_link(self.tree.links, mix, output, 0, 0)
