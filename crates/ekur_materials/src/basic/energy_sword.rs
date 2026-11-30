/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright © 2026 The Halo Archive */
//! The energy sword blade (shader 1273268522): a flowmapped, palette-coloured emissive blade, alpha blended. The
//! texture slots and constant offsets are those of the shader's `$Globals` constant buffer.
use crate::{
    EnergySword, Material, ShaderType, TextureType,
    utils::{bool_from_const, f32_from_const, get_post_texture},
};
use ekur_definitions::material::MaterialPostProcessing;

use anyhow::Result;

/// The shader's two compiled layouts: the blade (1273268522) scales its glow by the time of day's exposure; the hilt
/// core (-33047455) has no day and night exposure, so its `paletteHue` sits 16 bytes earlier and its exposure is 1.
#[derive(Clone, Copy)]
pub(crate) enum EnergySwordLayout {
    Blade,
    Hilt,
}

pub(crate) fn handle_energy_sword(
    post: &MaterialPostProcessing,
    material: &mut Material,
    layout: EnergySwordLayout,
) -> Result<()> {
    let hue = match layout {
        EnergySwordLayout::Blade => 480,
        EnergySwordLayout::Hilt => 464,
    };
    let (noon_exposure, midnight_exposure, noon_exposure_mult, midnight_exposure_mult) =
        match layout {
            EnergySwordLayout::Blade => (
                f32_from_const(material, 456)?,
                f32_from_const(material, 460)?,
                f32_from_const(material, 464)?,
                f32_from_const(material, 468)?,
            ),
            EnergySwordLayout::Hilt => (0.0, 0.0, 1.0, 1.0),
        };
    material.shader_type = ShaderType::EnergySword;
    get_post_texture(post, material, 112, TextureType::UvDistort)?;
    get_post_texture(post, material, 148, TextureType::EnergyLayer1)?;
    get_post_texture(post, material, 180, TextureType::Flowmap)?;
    get_post_texture(post, material, 212, TextureType::FlowmapOffset)?;
    get_post_texture(post, material, 248, TextureType::AlphaMap)?;
    get_post_texture(post, material, 296, TextureType::RevealGradient)?;
    get_post_texture(post, material, 364, TextureType::EnergyLayer2)?;
    get_post_texture(post, material, 416, TextureType::Palette)?;
    let sword = EnergySword {
        uv_distort_speed: f32_from_const(material, 240)?,
        uv_distort_transform: [
            f32_from_const(material, 128)?,
            f32_from_const(material, 132)?,
            f32_from_const(material, 136)?,
            f32_from_const(material, 140)?,
        ],
        tex_01_uv_dist: f32_from_const(material, 92)?,
        tex_01_uv_speed: f32_from_const(material, 144)?,
        tex_01_transform: [
            f32_from_const(material, 160)?,
            f32_from_const(material, 164)?,
            f32_from_const(material, 168)?,
            f32_from_const(material, 172)?,
        ],
        tex_01_power: f32_from_const(material, 408)?,
        tex_02_uv_dist: f32_from_const(material, 360)?,
        tex_02_uv_speed: f32_from_const(material, 356)?,
        tex_02_transform: [
            f32_from_const(material, 384)?,
            f32_from_const(material, 388)?,
            f32_from_const(material, 392)?,
            f32_from_const(material, 396)?,
        ],
        tex_02_power: f32_from_const(material, 412)?,
        flowmap_speed: f32_from_const(material, 104)?,
        flowmap_strength: f32_from_const(material, 176)?,
        flowmap_transform: [
            f32_from_const(material, 192)?,
            f32_from_const(material, 196)?,
            f32_from_const(material, 200)?,
            f32_from_const(material, 204)?,
        ],
        flip_flow_v: bool_from_const(material, 208)?,
        flowmap_offset_transform: [
            f32_from_const(material, 224)?,
            f32_from_const(material, 228)?,
            f32_from_const(material, 232)?,
            f32_from_const(material, 236)?,
        ],
        offsetmap_strength: f32_from_const(material, 244)?,
        alpha_dist_strength: f32_from_const(material, 108)?,
        tex_alpha_transform: [
            f32_from_const(material, 272)?,
            f32_from_const(material, 276)?,
            f32_from_const(material, 280)?,
            f32_from_const(material, 284)?,
        ],
        flip_alpha_v: bool_from_const(material, 288)?,
        edge_intensity: f32_from_const(material, 292)?,
        base_intensity: f32_from_const(material, 336)?,
        master_edges_intensity: f32_from_const(material, 96)?,
        reveal_edge_intensity: f32_from_const(material, 100)?,
        reveal_edge_gradient_transform: [
            f32_from_const(material, 320)?,
            f32_from_const(material, 324)?,
            f32_from_const(material, 328)?,
            f32_from_const(material, 332)?,
        ],
        reveal_edge_grad_color: (
            f32_from_const(material, 340)?,
            f32_from_const(material, 344)?,
            f32_from_const(material, 348)?,
        ),
        sword_fade_control: f32_from_const(material, 352)?,
        sword_idle_override: f32_from_const(material, 404)?,
        emissive_strength: f32_from_const(material, 400)?,
        palette_transform: [
            f32_from_const(material, 432)?,
            f32_from_const(material, 436)?,
            f32_from_const(material, 440)?,
            f32_from_const(material, 444)?,
        ],
        palette_v_coord: f32_from_const(material, 452)?,
        palette_hue: (
            f32_from_const(material, hue)?,
            f32_from_const(material, hue + 4)?,
            f32_from_const(material, hue + 8)?,
        ),
        alpha_multiplier: f32_from_const(material, 448)?,
        noon_exposure,
        midnight_exposure,
        noon_exposure_mult,
        midnight_exposure_mult,
    };
    material.energy_sword = Some(sword);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{EnergySwordLayout, handle_energy_sword};
    use crate::{Material, ShaderType, TextureType, utils::collect_constants};
    use ekur_definitions::material::{
        MaterialConstant, MaterialPostProcessTexture, MaterialPostProcessing,
    };
    use infinite_rs::tag::types::common_types::{FieldRealQuaternion, FieldWordInteger};

    // The default energy sword blade material (-516629453): its constant registers and (parameter index, bitmap) pairs
    const BLADE_CONSTANTS: [[f32; 4]; 33] = [
        [0.5, 200.0, 2.0, 20.0],
        [0.05, 0.0, 0.2, 800.0],
        [0.0, 0.0, 1e-45, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.2],
        [-0.7, 4.0, 7.0, 0.1],
        [0.6, 10.0, 0.3, 0.01],
        [0.0, 0.0, 1e-45, 0.0],
        [1.0, 0.5, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1e-45],
        [1.0, 0.75, 0.0, 0.0],
        [0.2, 0.0, 0.0, 1e-45],
        [1.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1e-45],
        [1.0, 1.0, 0.0, 0.0],
        [0.1, 0.5, 0.0, 0.0],
        [1e-45, 0.0, 0.0, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [0.0, 0.1, 0.0, 0.0],
        [1e-45, 0.0, 0.0, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [1.25, 0.116970696, 0.5332766, 1.0],
        [1.0, 0.0, 0.05, 0.0],
        [0.0, 1e-45, 0.0, 0.0],
        [2.0, 1.0, 0.5, 0.0],
        [30.0, 0.0, 1.0, 1.0],
        [0.0, 0.0, 1e-45, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [1.0, 0.0, -1.25, 1.0],
        [1.0, 0.4, 0.0, 0.0],
        [1.0, 1.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 0.0],
        [0.0, 2.0, 0.25, 0.0],
    ];
    const BLADE_TEXTURES: [(u16, i32); 11] = [
        (32, -792109821),
        (68, 10070),
        (112, 561571200),
        (148, -1907924496),
        (180, 15173),
        (212, 1423034032),
        (248, -792109821),
        (296, 1766289287),
        (364, 706762278),
        (416, -1961547419),
        (492, -1148422233),
    ];

    // The energy sword hilt core (-689489181, shader -33047455): its constant registers and (parameter index, bitmap) pairs
    const HILT_CONSTANTS: [[f32; 4]; 32] = [
        [0.5, 200.0, 2.0, 20.0],
        [0.05, 0.0, 0.2, 800.0],
        [0.0, 0.0, 1e-45, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [1e-45, 0.0, 0.0, 1.2],
        [-0.7, 4.0, 7.0, 0.1],
        [0.4, 15.0, -0.1, 0.01],
        [0.0, 0.0, 1e-45, 0.0],
        [1.0, 0.5, 0.0, 0.0],
        [0.3, 0.0, 0.0, 1e-45],
        [0.5, 0.5, 0.0, 0.0],
        [-0.20000002, 0.0, 0.0, 1e-45],
        [1.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1e-45],
        [1.0, 1.0, 0.0, 0.0],
        [0.1, 1.0, 0.0, 0.0],
        [1e-45, 0.0, 0.0, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [0.0, 0.75, 0.0, 0.0],
        [1e-45, 0.0, 0.0, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [1.5, 0.116970696, 0.23839766, 1.0],
        [1.0, 0.1, 0.0, 0.0],
        [0.0, 1e-45, 0.0, 0.0],
        [1.0, 0.5, 0.0, 0.0],
        [100.0, 1.0, 1.0, 1.0],
        [0.0, 0.0, 1e-45, 0.0],
        [2.0, 1.0, 0.05, 0.0],
        [1.0, 1.0, 0.0, 0.0],
        [1.0, 1.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 0.0],
        [0.0, 2.0, 0.25, 0.0],
    ];
    const HILT_TEXTURES: [(u16, i32); 11] = [
        (32, 10098),
        (68, 10070),
        (112, 561571200),
        (148, -1907924496),
        (180, 701814850),
        (212, 1423034032),
        (248, -1532846273),
        (296, 1766289287),
        (364, -347244753),
        (416, -151766846),
        (476, -1148422233),
    ];

    fn material(
        constants: &[[f32; 4]],
        textures: &[(u16, i32)],
        layout: EnergySwordLayout,
    ) -> Material {
        let mut post = MaterialPostProcessing::default();
        for &[x, y, z, w] in constants {
            post.material_constants.elements.push(MaterialConstant {
                register: FieldRealQuaternion { x, y, z, w },
            });
        }
        for &(index, bitmap) in textures {
            let mut texture = MaterialPostProcessTexture::default();
            texture.bitmap_reference.global_id = bitmap;
            texture.parameter_index = FieldWordInteger(index);
            post.textures.elements.push(texture);
        }
        let mut material = Material::default();
        collect_constants(&post, &mut material).unwrap();
        handle_energy_sword(&post, &mut material, layout).unwrap();
        material
    }

    #[test]
    fn the_hilt_core_reads_its_layout_without_the_day_and_night_exposure() {
        let material = material(&HILT_CONSTANTS, &HILT_TEXTURES, EnergySwordLayout::Hilt);
        let sword = material.energy_sword.unwrap();
        assert_eq!(material.textures[&TextureType::Palette], -151766846);
        assert_eq!(sword.emissive_strength, 100.0);
        assert_eq!(sword.palette_v_coord, 1.0);
        assert_eq!(sword.palette_hue, (1.0, 1.0, 1.0));
        assert_eq!(sword.sword_idle_override, 1.0);
        assert_eq!(
            (sword.noon_exposure_mult, sword.midnight_exposure_mult),
            (1.0, 1.0)
        );
    }

    fn blade() -> Material {
        let mut post = MaterialPostProcessing::default();
        for [x, y, z, w] in BLADE_CONSTANTS {
            post.material_constants.elements.push(MaterialConstant {
                register: FieldRealQuaternion { x, y, z, w },
            });
        }
        for (index, bitmap) in BLADE_TEXTURES {
            let mut texture = MaterialPostProcessTexture::default();
            texture.bitmap_reference.global_id = bitmap;
            texture.parameter_index = FieldWordInteger(index);
            post.textures.elements.push(texture);
        }
        let mut material = Material::default();
        collect_constants(&post, &mut material).unwrap();
        handle_energy_sword(&post, &mut material, EnergySwordLayout::Blade).unwrap();
        material
    }

    #[test]
    fn the_blade_reads_its_textures_by_slot() {
        let material = blade();
        assert!(matches!(material.shader_type, ShaderType::EnergySword));
        assert_eq!(material.textures[&TextureType::Palette], -1961547419);
        assert_eq!(material.textures[&TextureType::AlphaMap], -792109821);
        assert_eq!(material.textures[&TextureType::EnergyLayer1], -1907924496);
        assert_eq!(material.textures[&TextureType::EnergyLayer2], 706762278);
        assert_eq!(material.textures[&TextureType::Flowmap], 15173);
        assert_eq!(material.textures[&TextureType::FlowmapOffset], 1423034032);
        assert_eq!(material.textures[&TextureType::UvDistort], 561571200);
        assert_eq!(material.textures[&TextureType::RevealGradient], 1766289287);
    }

    #[test]
    fn the_blade_reads_its_constants_by_offset() {
        let sword = blade().energy_sword.unwrap();
        assert_eq!(sword.emissive_strength, 30.0);
        assert_eq!(sword.base_intensity, 1.25);
        assert_eq!(sword.edge_intensity, 0.1);
        assert_eq!(sword.master_edges_intensity, 0.6);
        assert_eq!(sword.flowmap_speed, 0.3);
        assert_eq!(sword.flowmap_strength, 0.2);
        assert_eq!(sword.uv_distort_transform, [1.0, 0.5, 0.0, 0.0]);
        assert_eq!(sword.tex_02_transform, [2.0, 1.0, 0.5, 0.0]);
        assert_eq!(sword.reveal_edge_grad_color.2, 1.0);
        assert_eq!(sword.palette_hue, (1.0, 1.0, 1.0));
        assert_eq!(sword.sword_fade_control, 1.0);
        assert!(!sword.flip_flow_v && !sword.flip_alpha_v);
    }
}
