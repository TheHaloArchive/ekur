/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright © 2026 The Halo Archive */
//! A research dump for shaders Ekur does not handle yet: for each given shader, every material that uses it with its raw
//! parameters, post-process textures and constants, and the shader tag (and the tags it depends on) as raw bytes.
use crate::{adapters::texture::extract_texture, utils::get_tags};
use ekur_definitions::material::MaterialTag;
use ekur_materials::TextureType;

use anyhow::Result;
use infinite_rs::ModuleFile;
use serde::Serialize;
use std::{
    collections::{HashMap, HashSet},
    fs::{File, create_dir_all, write},
    io::BufWriter,
    path::{Path, PathBuf},
};

const MATERIAL_GROUP: &str = "mat ";

#[derive(Serialize)]
struct ProbedParameter {
    name_id: i32,
    name: Option<String>,
    kind: String,
    bitmap: i32,
    color_argb: (f32, f32, f32, f32),
    real: f32,
    vector: (f32, f32, f32),
    register_offset: u16,
    register_size: u16,
}

#[derive(Serialize)]
struct ProbedTexture {
    bitmap: i32,
    parameter_index: u16,
}

#[derive(Serialize)]
struct ProbedPostProcess {
    textures: Vec<ProbedTexture>,
    constants: Vec<(f32, f32, f32, f32)>,
}

#[derive(Serialize)]
struct ProbedMaterial {
    material: i32,
    shader: i32,
    shader_group: String,
    alpha_blend_mode: String,
    parameters: Vec<ProbedParameter>,
    post_process: Vec<ProbedPostProcess>,
}

#[derive(Serialize)]
struct ProbedTag {
    tag_id: i32,
    tag_group: String,
    tag_name: String,
    module: usize,
    index: usize,
    bytes: usize,
    dependencies: Vec<(String, i32)>,
    resources: Vec<usize>,
}

fn probe_material(id: i32, tag: &MaterialTag, strings: &HashMap<i32, String>) -> ProbedMaterial {
    let parameters = tag
        .material_parameters
        .elements
        .iter()
        .map(|p| ProbedParameter {
            name_id: p.parameter_name.0,
            name: strings.get(&p.parameter_name.0).cloned(),
            kind: format!("{:?}", p.parameter_type.0),
            bitmap: p.bitmap.global_id,
            color_argb: (p.color.a, p.color.r, p.color.g, p.color.b),
            real: p.real.0,
            vector: (p.vector.x, p.vector.y, p.vector.z),
            register_offset: p.register_offset.0,
            register_size: p.register_size.0,
        })
        .collect();
    let post_process = tag
        .post_process_definition
        .elements
        .iter()
        .map(|pp| ProbedPostProcess {
            textures: pp
                .textures
                .elements
                .iter()
                .map(|t| ProbedTexture {
                    bitmap: t.bitmap_reference.global_id,
                    parameter_index: t.parameter_index.0,
                })
                .collect(),
            constants: pp
                .material_constants
                .elements
                .iter()
                .map(|c| (c.register.x, c.register.y, c.register.z, c.register.w))
                .collect(),
        })
        .collect();
    ProbedMaterial {
        material: id,
        shader: tag.material_shader.global_id,
        shader_group: tag.material_shader.group.clone(),
        alpha_blend_mode: format!("{:?}", tag.alpha_blend_mode.0),
        parameters,
        post_process,
    }
}

/// Writes the tag with this id (raw, header included) and its resources; returns the ids of the tags it depends on.
fn dump_tag(tag_id: i32, modules: &mut [ModuleFile], out: &Path) -> Result<Vec<i32>> {
    for (module_index, module) in modules.iter_mut().enumerate() {
        let Some(index) = module.files.iter().position(|f| f.tag_id == tag_id) else {
            continue;
        };
        let Some(entry) = module.read_tag(index as u32)? else {
            continue;
        };
        let raw = entry.get_raw_data(true)?;
        let dependencies: Vec<(String, i32)> = entry
            .tag_info
            .as_ref()
            .map(|info| {
                info.dependencies
                    .iter()
                    .map(|d| (d.tag_group.clone(), d.tag_id))
                    .collect()
            })
            .unwrap_or_default();
        let group = entry.tag_group.trim().replace(['/', '\\', ' '], "_");
        let manifest = ProbedTag {
            tag_id,
            tag_group: entry.tag_group.clone(),
            tag_name: entry.tag_name.clone(),
            module: module_index,
            index,
            bytes: raw.len(),
            dependencies: dependencies.clone(),
            resources: Vec::new(),
        };
        write(out.join(format!("{group}_{tag_id}.bin")), &raw)?;
        module.files[index].data_stream = None;

        // A tag's resources (shader bytecode among them) are entries of their own, whose parent is the tag
        let mut resources = Vec::new();
        let children: Vec<usize> = (0..module.files.len())
            .filter(|&i| module.files[i].parent_index == index as i32)
            .collect();
        for child in children {
            if let Some(resource) = module.read_tag(child as u32)? {
                let bytes = resource.get_raw_data(true)?;
                write(
                    out.join(format!("{group}_{tag_id}_resource_{child}.bin")),
                    &bytes,
                )?;
                resources.push(child);
            }
            module.files[child].data_stream = None;
        }
        let manifest = ProbedTag {
            resources,
            ..manifest
        };
        serde_json::to_writer_pretty(
            BufWriter::new(File::create(out.join(format!("{group}_{tag_id}.json")))?),
            &manifest,
        )?;
        return Ok(dependencies.into_iter().map(|d| d.1).collect());
    }
    println!("probe: tag {tag_id} is in no module");
    Ok(Vec::new())
}

pub(crate) fn probe_shaders(
    modules: &mut [ModuleFile],
    shaders: &[i32],
    depth: u32,
    strings: &HashMap<i32, String>,
    save_path: &str,
) -> Result<()> {
    let out = PathBuf::from(save_path).join("probe");
    create_dir_all(out.join("materials"))?;
    create_dir_all(out.join("tags"))?;

    let wanted: HashSet<i32> = shaders.iter().copied().collect();
    let materials = get_tags::<MaterialTag>(MATERIAL_GROUP, modules)?;
    let mut found = 0;
    // Ekur only extracts the bitmaps of shaders it handles: these materials' own go into <save-path>/probe/bitmaps
    let mut bitmaps = HashMap::new();
    for (id, tag) in &materials {
        if !wanted.contains(&tag.material_shader.global_id) {
            continue;
        }
        found += 1;
        for pp in &tag.post_process_definition.elements {
            for t in &pp.textures.elements {
                bitmaps.insert(t.bitmap_reference.global_id, TextureType::Color);
            }
        }
        let probed = probe_material(*id, tag, strings);
        serde_json::to_writer_pretty(
            BufWriter::new(File::create(
                out.join("materials").join(format!("{id}.json")),
            )?),
            &probed,
        )?;
    }
    println!("probe: {found} materials use the shaders {shaders:?}");
    bitmaps.retain(|id, _| *id != -1 && *id != 0);
    let bitmap_count = bitmaps.len();
    extract_texture(
        modules,
        bitmaps,
        &HashMap::new(),
        &HashMap::new(),
        &out.to_string_lossy(),
    )?;
    println!(
        "probe: {bitmap_count} bitmaps written to {}",
        out.join("bitmaps").display()
    );

    // The shader tags, then what they depend on, `depth` levels down
    let mut seen = HashSet::new();
    let mut level: Vec<i32> = shaders.to_vec();
    for _ in 0..=depth {
        let mut next = Vec::new();
        for tag_id in level {
            if seen.insert(tag_id) {
                next.extend(dump_tag(tag_id, modules, &out.join("tags"))?);
            }
        }
        level = next;
    }
    println!("probe: {} tags written to {}", seen.len(), out.display());
    Ok(())
}
