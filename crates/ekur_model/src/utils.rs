/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright © 2026 The Halo Archive */
use ekur_definitions::render_model::{
    LodFlags, MeshResourceGroupBlock, RasterizerVertexBuffer, SectionLods, VertexBufferUsage,
};

use anyhow::Result;
use byteorder::WriteBytesExt;
use infinite_rs::{ModuleFile, tag::types::common_types::FieldBlock};
use std::io::Write;

/// Returns a section's first LOD, if it has one.
///
/// A section's LOD list is normally never empty, but on Linux a rare decompression-time
/// corruption (see the Linux full-dump investigation) can leave it empty for a handful of tags.
/// Callers should treat a missing LOD the same as "nothing to write for this section" instead of
/// indexing into an empty list and panicking the whole dump.
pub(crate) fn first_lod(section_lods: &FieldBlock<SectionLods>) -> Option<&SectionLods> {
    section_lods.elements.first()
}

/// Whether a section counts toward the model's section total / should be written at all: it must
/// have a LOD, that LOD must target LOD0, and must not be a shadow-proxy-only LOD.
pub(crate) fn section_will_be_written(section_lods: &FieldBlock<SectionLods>) -> bool {
    first_lod(section_lods).is_some_and(|lod| {
        lod.lod_flags.0.contains(LodFlags::LOD0) && lod.lod_has_shadow_proxies.0 != 1
    })
}

/// Resolves a `vertex_buffer_index` read from tag data into the buffer it refers to.
///
/// `-1` is the documented sentinel for "no buffer" and always resolves to `None`. On Linux, rare
/// decompression-time corruption (see the Linux full-dump investigation) can turn that `-1` into
/// a different negative value (observed in practice: `-256`), which a bare `== -1` check misses
/// and which then panics as an out-of-bounds index once cast to `usize`. Treating every index
/// that doesn't resolve to a real buffer (negative, or past the end of the list) the same as
/// "none" covers both the documented sentinel and the corrupted case.
pub(crate) fn resolve_vertex_buffer(
    vertex_buffers: &FieldBlock<RasterizerVertexBuffer>,
    index: i16,
) -> Option<&RasterizerVertexBuffer> {
    usize::try_from(index)
        .ok()
        .and_then(|idx| vertex_buffers.elements.get(idx))
}

pub(super) fn get_resource_data(
    offset: usize,
    length: usize,
    resource_buffers: &[Vec<u8>],
) -> Vec<u8> {
    let mut output = vec![0u8; length];
    let mut resource_index = 0;
    let mut resource_position = 0;
    let mut output_position = 0;

    while output_position < length && resource_index < resource_buffers.len() {
        let resource_buffer = &resource_buffers[resource_index];

        if offset >= resource_position + resource_buffer.len() {
            resource_position += resource_buffer.len();
            resource_index += 1;
            continue;
        }

        let mut offset_in_block = 0;
        if offset > resource_position {
            offset_in_block += offset - resource_position;
            resource_position += offset_in_block;
        }

        let bytes_to_copy = (length - output_position).min(resource_buffer.len() - offset_in_block);
        output[output_position..output_position + bytes_to_copy]
            .copy_from_slice(&resource_buffer[offset_in_block..offset_in_block + bytes_to_copy]);

        output_position += bytes_to_copy;
        resource_position += bytes_to_copy;
        resource_index += 1;
    }

    output
}

pub(super) fn get_buffers(
    indices: (usize, usize),
    modules: &mut [ModuleFile],
    vertex_buffers: &Vec<RasterizerVertexBuffer>,
) -> Result<Vec<Vec<u8>>> {
    let module = &mut modules[indices.0];
    let mut buffers = Vec::new();
    {
        let tag = &module.files[indices.1];
        if tag.resource_count != 0 {
            let resources = module.resource_indices[tag.resource_index as usize
                ..tag.resource_index as usize + tag.resource_count as usize]
                .to_vec();
            for resource in resources {
                let tag_thing = module.read_tag(resource)?;
                if let Some(tag_thing) = tag_thing {
                    buffers.push(tag_thing.get_raw_data(true)?);
                }
                module.files[resource as usize].data_stream = None;
            }
        } else {
            for vb in vertex_buffers {
                buffers.push(vb.data.data.clone());
            }
        }
    }
    Ok(buffers)
}

pub(super) fn data_exists<R: Write>(
    lod_data: &SectionLods,
    api_resource: Option<&MeshResourceGroupBlock>,
    writer: &mut R,
    usage: VertexBufferUsage,
) -> Result<()> {
    let mut vert = false;
    if let Some(api_resource) = api_resource {
        vert = lod_data.vertex_buffer_indices.elements.iter().any(|x| {
            resolve_vertex_buffer(&api_resource.resource.data.vertex_buffers, x.vertex_buffer_index.0)
                .is_some_and(|buffer| buffer.vertex_buffer_usage.0 == usage)
        });
    }
    writer.write_u8(if vert { 1 } else { 0 })?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use ekur_definitions::render_model::{RenderGeometryApiResource, VertexBufferIndex};
    use infinite_rs::tag::types::common_types::{
        FieldArray, FieldBlock, FieldLongEnum, FieldShortInteger, FieldTagResource,
    };

    fn lods_with_index(index: i16) -> SectionLods {
        SectionLods {
            vertex_buffer_indices: FieldArray {
                elements: vec![VertexBufferIndex {
                    vertex_buffer_index: FieldShortInteger(index),
                }],
            },
            ..Default::default()
        }
    }

    fn api_resource_with_one_buffer(usage: VertexBufferUsage) -> MeshResourceGroupBlock {
        // `FieldTagResource` and `FieldBlock` (from infinite-rs) have private bookkeeping fields,
        // so their public fields are set by mutation rather than struct-literal update syntax.
        let mut vertex_buffers = FieldBlock::<RasterizerVertexBuffer>::default();
        vertex_buffers.elements = vec![RasterizerVertexBuffer {
            vertex_buffer_usage: FieldLongEnum(usage),
            ..Default::default()
        }];

        let mut resource = FieldTagResource::<RenderGeometryApiResource>::default();
        resource.data = RenderGeometryApiResource {
            vertex_buffers,
            ..Default::default()
        };

        MeshResourceGroupBlock { resource }
    }

    /// Reproduces the Linux full-dump panic: `vertex_buffer_index.0` decodes to an out-of-range
    /// index (observed in practice: `407` into a 392-long list) instead of the `-1` sentinel for
    /// "no buffer". `data_exists` must treat that the same as "none" instead of indexing out of
    /// bounds and panicking the whole dump.
    #[test]
    fn data_exists_treats_out_of_range_index_as_absent_instead_of_panicking() {
        let lod_data = lods_with_index(407);
        let api_resource = api_resource_with_one_buffer(VertexBufferUsage::Position);
        let mut out = Vec::new();

        data_exists(
            &lod_data,
            Some(&api_resource),
            &mut out,
            VertexBufferUsage::Position,
        )
        .expect("an out-of-range index must not panic");

        assert_eq!(out, vec![0], "no match should be written as 0");
    }

    /// The `-1` sentinel still means "no buffer" (unchanged behaviour).
    #[test]
    fn data_exists_treats_negative_one_as_absent() {
        let lod_data = lods_with_index(-1);
        let api_resource = api_resource_with_one_buffer(VertexBufferUsage::Position);
        let mut out = Vec::new();

        data_exists(
            &lod_data,
            Some(&api_resource),
            &mut out,
            VertexBufferUsage::Position,
        )
        .unwrap();

        assert_eq!(out, vec![0]);
    }

    /// A genuinely in-range, matching index is still found (unchanged behaviour).
    #[test]
    fn data_exists_finds_a_matching_in_range_index() {
        let lod_data = lods_with_index(0);
        let api_resource = api_resource_with_one_buffer(VertexBufferUsage::Position);
        let mut out = Vec::new();

        data_exists(
            &lod_data,
            Some(&api_resource),
            &mut out,
            VertexBufferUsage::Position,
        )
        .unwrap();

        assert_eq!(out, vec![1]);
    }

    fn lod_block(elements: Vec<SectionLods>) -> FieldBlock<SectionLods> {
        let mut block = FieldBlock::<SectionLods>::default();
        block.elements = elements;
        block
    }

    /// Reproduces the Linux full-dump panic: a section's LOD list decodes empty (observed in
    /// practice: "the len is 0 but the index is 0") instead of having the usual single entry.
    /// `first_lod` must return `None`, and `section_will_be_written` must treat that the same as
    /// "nothing to write", instead of indexing `[0]` into an empty list and panicking.
    #[test]
    fn empty_lod_list_is_handled_without_panicking() {
        let empty = lod_block(vec![]);
        assert!(first_lod(&empty).is_none());
        assert!(!section_will_be_written(&empty));
    }

    /// A normal section with a matching LOD0 (and no shadow-proxy flag) is written.
    #[test]
    fn lod0_without_shadow_proxies_will_be_written() {
        let block = lod_block(vec![SectionLods {
            lod_flags: infinite_rs::tag::types::common_types::FieldWordFlags(LodFlags::LOD0),
            ..Default::default()
        }]);
        assert!(section_will_be_written(&block));
    }

    /// A shadow-proxy-only LOD0 is not written (unchanged behaviour).
    #[test]
    fn shadow_proxy_lod_will_not_be_written() {
        let block = lod_block(vec![SectionLods {
            lod_flags: infinite_rs::tag::types::common_types::FieldWordFlags(LodFlags::LOD0),
            lod_has_shadow_proxies: infinite_rs::tag::types::common_types::FieldWordInteger(1),
            ..Default::default()
        }]);
        assert!(!section_will_be_written(&block));
    }
}
