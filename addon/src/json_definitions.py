# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 The Halo Archive
from collections import OrderedDict
from typing import TypedDict

__all__ = [
    "StyleInfo",
    "get_intentions",
    "DecalSlot",
    "DiffuseInfo",
    "SelfIllum",
    "CommonMaterial",
    "CommonLayer",
    "CommonRegion",
    "CommonCoating",
    "CoatingGlobalEntry",
    "CoatingGlobalEntries",
    "CommonStyleListEntry",
    "CommonStyleList",
    "CustomizationAttachment",
    "CustomizationPermutation",
    "CustomizationRegion",
    "CustomizationTheme",
    "CustomizationGlobals",
    "CustomizationKit",
    "Instance",
    "Level",
    "ColorDecal",
    "ForgeObjectRepresentation",
    "ForgeObject",
    "ForgeObjectCategory",
    "ForgeObjectDefinition",
    "PermutationName",
    "NameRegion",
    "Armor",
    "CylixVanityResponse",
    "IndexEntry",
    "CylixIndex",
    "Identifier",
    "RegionData",
    "CoreRegion",
    "CylixCore",
    "Asset",
    "Coating",
    "Attachment",
]


class StyleInfo(TypedDict):
    texel_density: tuple[float, float]
    material_offset: tuple[float, float]
    stylelist: int
    region_name: int
    base_intention: int
    mask0_red_intention: int
    mask0_green_intention: int
    mask0_blue_intention: int
    mask1_red_intention: int
    mask1_green_intention: int
    mask1_blue_intention: int
    supported_layers: int
    enable_damage: bool


def get_intentions(style_info: StyleInfo) -> list[int]:
    return [
        style_info["base_intention"],
        style_info["mask0_red_intention"],
        style_info["mask0_green_intention"],
        style_info["mask0_blue_intention"],
        style_info["mask1_red_intention"],
        style_info["mask1_green_intention"],
        style_info["mask1_blue_intention"],
    ]


class DecalSlot(TypedDict):
    top_color: tuple[float, float, float]
    mid_color: tuple[float, float, float]
    bot_color: tuple[float, float, float]
    roughness_white: float
    roughness_black: float
    metallic: float


class DiffuseInfo(TypedDict):
    metallic_white: float
    metallic_black: float
    roughness_white: float
    roughness_black: float
    si_color_tint: tuple[float, float, float]
    si_intensity: float
    si_amount: float
    color_tint: tuple[float, float, float]


class SelfIllum(TypedDict):
    color: tuple[float, float, float]
    intensity: float
    opacity: float


class EnergySwordInfo(TypedDict):
    """The energy sword blade (shader 1273268522). Transforms are [scale u, scale v, offset u, offset v]."""

    uv_distort_speed: float
    uv_distort_transform: list[float]
    tex_01_uv_dist: float
    tex_01_uv_speed: float
    tex_01_transform: list[float]
    tex_01_power: float
    tex_02_uv_dist: float
    tex_02_uv_speed: float
    tex_02_transform: list[float]
    tex_02_power: float
    flowmap_speed: float
    flowmap_strength: float
    flowmap_transform: list[float]
    flip_flow_v: bool
    flowmap_offset_transform: list[float]
    offsetmap_strength: float
    alpha_dist_strength: float
    tex_alpha_transform: list[float]
    flip_alpha_v: bool
    edge_intensity: float
    base_intensity: float
    master_edges_intensity: float
    reveal_edge_intensity: float
    reveal_edge_gradient_transform: list[float]
    reveal_edge_grad_color: tuple[float, float, float]
    sword_fade_control: float
    sword_idle_override: float
    emissive_strength: float
    palette_transform: list[float]
    palette_v_coord: float
    palette_hue: tuple[float, float, float]
    alpha_multiplier: float
    noon_exposure: float
    midnight_exposure: float
    noon_exposure_mult: float
    midnight_exposure_mult: float


class ColorDecal(TypedDict):
    opacity: float
    metallic: float
    roughness: float


class SkinInfo(TypedDict):
    sss_strength: float
    specular_intensity: float
    specular_white: float
    specular_black: float
    pore_normal_intensity: float
    micro_normal_intensity: float
    micro_normal_scale: tuple[float, float]


class HairInfo(TypedDict):
    tint_color: tuple[float, float, float]
    roughness_white: float
    roughness_black: float
    ior: float


class ConemapInfo(TypedDict):
    parallax_depth: float
    parallax_height_offset: float
    quality: float
    cone_step_fade_near: float
    cone_step_fade_far: float
    conemap_texture_transform: tuple[float, float, float, float]


class MacroMaskInfo(TypedDict):
    macro_normal_map_transform: tuple[float, float, float, float]
    macro_normal_intensity: float
    macro_control_map_transform: tuple[float, float, float, float]
    macro_roughness_intensity: float
    macro_occlusion_intensity: float
    macro_metallic_intensity: float
    macro_cavity_intensity: float
    macro_cavity_exponent: float
    has_color: bool
    macro_color_map_transform: tuple[float, float, float, float]
    macro_color_intensity: float


class ExtraLayerData(TypedDict):
    opacity: float
    height_blend_range: float
    height_accumulation: float


class RohgLayer(TypedDict):
    color_blend_mode: int
    normal_blend_mode: int
    invert_height_blend: bool
    texture_bomb_enabled: bool
    texture_bomb_height_blend_enabled: bool
    texture_bomb_offset_strength: float
    texture_bomb_mask_contrast: float
    texture_bomb_height_mask_range: float
    micro_tessellation_scale: float
    height_scale: float
    roughness_white: float
    roughness_black: float
    ior: float
    normal_intensity: float
    metallic: float
    top_color: tuple[float, float, float]
    mid_color: tuple[float, float, float]
    bottom_color: tuple[float, float, float]
    normal_map_texture_transform: tuple[float, float, float, float]
    control_map_texture_transform: tuple[float, float, float, float]
    extra_data: ExtraLayerData | None


class RohmLayer(TypedDict):
    color_blend_mode: int
    normal_blend_mode: int
    invert_height_blend: bool
    texture_bomb_enabled: bool
    texture_bomb_height_blend_enabled: bool
    texture_bomb_offset_strength: float
    texture_bomb_mask_contrast: float
    texture_bomb_height_mask_range: float
    micro_tessellation_scale: float
    height_scale: float
    roughness_white: float
    roughness_black: float
    ior: float
    normal_intensity: float
    metallic_white: float
    metallic_black: float
    color_tint: tuple[float, float, float]
    color_map_texture_transform: tuple[float, float, float, float]
    normal_map_texture_transform: tuple[float, float, float, float]
    control_map_texture_transform: tuple[float, float, float, float]
    extra_data: ExtraLayerData | None


class NnhgLayer(TypedDict):
    color_blend_mode: int
    normal_blend_mode: int
    invert_height_blend: bool
    texture_bomb_enabled: bool
    texture_bomb_height_blend_enabled: bool
    texture_bomb_offset_strength: float
    texture_bomb_mask_contrast: float
    texture_bomb_height_mask_range: float
    micro_tessellation_scale: float
    height_scale: float
    roughness_white: float
    roughness_black: float
    ior: float
    normal_intensity: float
    metallic: float
    top_color: tuple[float, float, float]
    mid_color: tuple[float, float, float]
    bottom_color: tuple[float, float, float]
    packed_map_texture_transform: tuple[float, float, float, float]
    extra_data: ExtraLayerData | None


class LevelLayer(TypedDict):
    layer_type: str
    rohg: RohgLayer | None
    rohm: RohmLayer | None
    nnhg: NnhgLayer | None


class LayeredLevel(TypedDict):
    level_type: str
    conemap_info: ConemapInfo | None
    macro_mask_info: MacroMaskInfo | None
    layers: list[LevelLayer] | None


class ColorTintDecal(TypedDict):
    opacity: float
    tint_color: tuple[float, float, float]
    metallic: float
    roughness: float
    normal_intensity: float


class CommonMaterial(TypedDict):
    textures: dict[str, int]
    shader_type: str
    alpha_blend_mode: str
    style_info: StyleInfo | None
    diffuse_info: DiffuseInfo | None
    illum_info: SelfIllum | None
    decal_slots: DecalSlot | None
    color_decal: ColorDecal | None
    color_tint_decal: ColorTintDecal | None
    skin: SkinInfo | None
    hair: HairInfo | None
    layered_level: LayeredLevel | None
    energy_sword: EnergySwordInfo | None


class CommonLayer(TypedDict):
    index: int
    disabled: bool
    gradient_transform: tuple[float, float]
    normal_transform: tuple[float, float]
    gradient_bitmap: int
    normal_bitmap: int
    roughness: float
    roughness_white: float
    roughness_black: float
    metallic: float
    emissive_amount: float
    top_color: tuple[float, float, float]
    mid_color: tuple[float, float, float]
    bot_color: tuple[float, float, float]
    scratch_roughness: float
    scratch_metallic: float
    scratch_color: tuple[float, float, float]


class CommonRegion(TypedDict):
    layers: dict[str, CommonLayer]


class CommonCoating(TypedDict):
    grime_amount: float
    scratch_amount: float
    grime_swatch: CommonLayer
    regions: dict[str, CommonRegion]


class CoatingGlobalEntry(TypedDict):
    fallback: int
    layer: CommonLayer


class CoatingGlobalEntries(TypedDict):
    entries: dict[str, CoatingGlobalEntry]


class CommonStyleListEntry(TypedDict):
    reference: str
    name: str


class CommonStyleList(TypedDict):
    default_style: CommonStyleListEntry
    styles: OrderedDict[str, CommonStyleListEntry]


class CustomizationAttachment(TypedDict):
    tag_id: int
    marker_name: int
    model: str


class CustomizationPermutation(TypedDict):
    name: int
    attachment: CustomizationAttachment | None


class CustomizationRegion(TypedDict):
    name: str
    name_int: int
    permutations: list[CustomizationPermutation]
    permutation_regions: list[int]


class CustomizationKit(TypedDict):
    name: int
    regions: list[CustomizationRegion]


class CustomizationTheme(TypedDict):
    name: str
    variant_name: int
    attachments: list[CustomizationAttachment]
    regions: list[CustomizationRegion]
    prosthetics: list[CustomizationRegion]
    body_types: list[CustomizationRegion]
    kits: list[CustomizationKit]


class CustomizationGlobals(TypedDict):
    model: str
    themes: list[CustomizationTheme]


class Instance(TypedDict):
    global_id: int
    position: tuple[float, float, float]
    scale: tuple[float, float, float]
    forward: tuple[float, float, float]
    left: tuple[float, float, float]
    up: tuple[float, float, float]
    material: list[int]
    bounding_box_index: int


class Level(TypedDict):
    instances: list[Instance]


class ForgeObjectRepresentation(TypedDict):
    name: str
    name_int: int
    model: str
    variant: int
    style: int
    is_rtgo: bool


class ForgeObject(TypedDict):
    name: str
    id: int
    default_variant: int
    representations: list[ForgeObjectRepresentation]


class ForgeObjectCategory(TypedDict):
    name: str
    sub_categories: list["ForgeObjectCategory"] | None
    objects: list[ForgeObject] | None


class ForgeObjectDefinition(TypedDict):
    root_categories: list[ForgeObjectCategory]
    objects: dict[str, ForgeObject]


class PermutationName(TypedDict):
    name: str


class NameRegion(TypedDict):
    name: str
    permutations: dict[str, PermutationName]


class Armor(TypedDict):
    core: str
    theme: str
    coating: str
    helmet: str
    helmetAttachment: str
    visor: str
    chestAttachment: str
    leftShoulderPad: str
    rightShoulderPad: str
    gloves: str
    wristAttachment: str
    kneepads: str
    hipAttachment: str


class CylixVanityResponse(TypedDict):
    armor: Armor


class IndexEntry(TypedDict):
    title: str
    res: str
    type: str


class CylixIndex(TypedDict):
    manifest: list[tuple[str, IndexEntry]]


class Identifier(TypedDict):
    m_identifier: int


class RegionData(TypedDict):
    RegionId: Identifier
    PermutationId: Identifier


class ProstheticRegion(TypedDict):
    Full: list[RegionData]
    Half: list[RegionData]
    Extremity: list[RegionData]


class CoreRegion(TypedDict):
    BaseRegionData: list[RegionData]
    BodyTypeSmallOverrides: list[RegionData]
    BodyTypeLargeOverrides: list[RegionData]
    ProstheticLeftArmOverrides: ProstheticRegion
    ProstheticRightArmOverrides: ProstheticRegion
    ProstheticLeftLegOverrides: ProstheticRegion
    ProstheticRightLegOverrides: ProstheticRegion


class CylixCore(TypedDict):
    CoreRegionData: CoreRegion


class Asset(TypedDict):
    RegionData: list[RegionData]


class Coating(TypedDict):
    StyleId: Identifier


class Attachment(TypedDict):
    TagId: int


class ForgeLayer(TypedDict):
    name: int
    layer: CommonLayer


class ForgeMaterial(TypedDict):
    layers: dict[str, ForgeLayer]
    colors: list[tuple[float, float, float]]
