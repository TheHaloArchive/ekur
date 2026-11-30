/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright © 2026 The Halo Archive */
use ekur_definitions::stringlist::{UnicodeStringListGroup, UnicodeStringListResource};

use anyhow::Result;
use infinite_rs::ModuleFile;
use std::collections::HashMap;

/// Resolves a string lookup's `offset` into its null-terminated UTF-8 string within `data`.
///
/// `-1` is the documented sentinel for "no string"; on Linux, rare decompression-time corruption
/// (see the Linux full-dump investigation) can turn that into a different, still-negative or
/// out-of-range value, which would otherwise panic by slicing past the end of `data`. Treating
/// anything that doesn't resolve to a real offset the same as "no string" covers both the
/// documented sentinel and the corrupted case.
fn resolve_string(data: &[u8], offset: i32) -> Option<String> {
    let offset = usize::try_from(offset).ok()?;
    let tail = data.get(offset..)?;
    let bytes = tail.split(|x| *x == 0).next().unwrap_or(&[]);
    Some(String::from_utf8_lossy(bytes).to_string())
}

pub fn process_stringlists(
    stringlists: &HashMap<(usize, usize, i32), UnicodeStringListGroup>,
    modules: &mut [ModuleFile],
) -> Result<HashMap<i32, String>> {
    let mut strings = HashMap::new();
    for stringlist in stringlists {
        let tag = &modules[stringlist.0.0].files[stringlist.0.1];
        let resource = modules[stringlist.0.0].resource_indices[tag.resource_index as usize];
        let res = modules[stringlist.0.0].read_tag(resource)?;
        if let Some(res) = res {
            let resource = res.read_metadata::<UnicodeStringListResource>()?;
            for string in &resource.string_lookup_info.elements {
                if let Some(string_data) =
                    resolve_string(&resource.string_data_utf8.data, string.offset.0)
                {
                    strings.insert(string.string_id.0, string_data);
                }
            }
        }
    }
    Ok(strings)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The documented `-1` sentinel means "no string".
    #[test]
    fn resolve_string_treats_negative_one_as_absent() {
        assert_eq!(resolve_string(b"hello\0world\0", -1), None);
    }

    /// Reproduces the Linux full-dump panic: `offset.0` decodes to a different negative value
    /// (not `-1`) instead of the sentinel. Must not panic, and must be treated as absent.
    #[test]
    fn resolve_string_treats_other_negative_values_as_absent_instead_of_panicking() {
        assert_eq!(resolve_string(b"hello\0world\0", -256), None);
    }

    /// An offset past the end of the data must not panic either.
    #[test]
    fn resolve_string_treats_out_of_range_offset_as_absent() {
        assert_eq!(resolve_string(b"hello\0", 100), None);
    }

    /// A genuine, in-range offset still resolves to its null-terminated string.
    #[test]
    fn resolve_string_finds_a_valid_string() {
        assert_eq!(
            resolve_string(b"hello\0world\0", 6),
            Some("world".to_string())
        );
    }
}
