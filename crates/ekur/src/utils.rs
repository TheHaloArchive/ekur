/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Copyright © 2026 The Halo Archive */
use std::{
    collections::HashMap,
    fs::File,
    io::{BufRead, BufReader},
    path::Path,
};

use anyhow::Result;
use infinite_rs::{ModuleFile, module::file::TagStructure};

pub(crate) fn load_modules<P: AsRef<Path>>(deploy_path: P) -> Result<Vec<ModuleFile>> {
    let mut modules = Vec::new();
    for entry in walkdir::WalkDir::new(deploy_path)
        .into_iter()
        .filter_map(|e| e.ok())
    {
        if entry.file_type().is_file() {
            let file_path = entry.path().to_str();
            if let Some(file_path) = file_path
                && file_path.ends_with(".module")
                && !file_path.contains("ds")
            {
                let module = ModuleFile::from_path(file_path)?;
                modules.push(module);
            }
        }
    }
    Ok(modules)
}

/// Loads the tag at `idx` of `module` and, if it exists, reads its metadata as `T`.
///
/// Kept separate from the `get_tags*` loops below so a single tag's `Err` can be caught and
/// turned into a warning instead of aborting the whole dump (see [`record_tag`]).
fn load_tag<T: TagStructure + Default>(
    module: &mut ModuleFile,
    idx: u32,
) -> Result<Option<(i32, T)>> {
    let tag = module.read_tag(idx)?;
    if let Some(tag) = tag {
        let mat = tag.read_metadata::<T>()?;
        Ok(Some((tag.tag_id, mat)))
    } else {
        Ok(None)
    }
}

/// Records the outcome of loading one tag: inserts it on success, does nothing if the tag was
/// absent, and on failure warns and skips it instead of propagating the error.
///
/// On Linux, a full dump can occasionally fail to parse one of the thousands of tags in a group
/// (observed with a handful of large "jmad"/`AnimationGraph` tags) due to what evidence points to
/// as a rare decompression-time corruption affecting a few bytes deep inside an otherwise
/// correctly-decompressed, multi-hundred-kilobyte buffer; the exact same game files dump
/// successfully on Windows. Aborting the entire multi-hour, thousands-of-tags dump over one such
/// tag is disproportionate, so the affected tag is skipped and reported instead.
fn record_tag<T>(tags: &mut HashMap<i32, T>, tag_group: &str, result: Result<Option<(i32, T)>>) {
    match result {
        Ok(Some((tag_id, value))) => {
            tags.insert(tag_id, value);
        }
        Ok(None) => {}
        Err(err) => {
            eprintln!("warning: skipping a {tag_group} tag that failed to load: {err}");
        }
    }
}

pub(crate) fn get_tags<T: TagStructure + Default>(
    tag_group: &str,
    modules: &mut [ModuleFile],
) -> Result<HashMap<i32, T>> {
    let mut tags = HashMap::new();
    for module in modules.iter_mut() {
        for idx in 0..module.files.len() {
            if module.files[idx].tag_group == tag_group {
                let result = load_tag::<T>(module, idx as u32);
                record_tag(&mut tags, tag_group, result);
            }
            module.files[idx].data_stream = None;
        }
    }
    Ok(tags)
}

pub(crate) fn get_tag<T: TagStructure + Default>(
    tag_id: i32,
    modules: &mut [ModuleFile],
) -> Result<Option<T>> {
    for module in modules.iter_mut() {
        for idx in 0..module.files.len() {
            if module.files[idx].tag_id == tag_id {
                match load_tag::<T>(module, idx as u32) {
                    Ok(Some((_, value))) => {
                        module.files[idx].data_stream = None;
                        return Ok(Some(value));
                    }
                    Ok(None) => {}
                    Err(err) => eprintln!("warning: failed to load tag {tag_id}: {err}"),
                }
            }
            module.files[idx].data_stream = None;
        }
    }
    Ok(None)
}

pub(crate) fn get_tags_w_index<T: TagStructure + Default>(
    tag_group: &str,
    module: &mut ModuleFile,
    module_index: usize,
) -> Result<HashMap<(usize, usize, i32), T>> {
    let mut tags = HashMap::new();
    for idx in 0..module.files.len() {
        if module.files[idx].tag_group == tag_group {
            match load_tag::<T>(module, idx as u32) {
                Ok(Some((tag_id, value))) => {
                    tags.insert((module_index, idx, tag_id), value);
                }
                Ok(None) => {}
                Err(err) => {
                    eprintln!("warning: skipping a {tag_group} tag that failed to load: {err}");
                }
            }
        }
        module.files[idx].data_stream = None;
    }
    Ok(tags)
}

pub(crate) fn get_strings(path: &str) -> Result<HashMap<i32, String>> {
    let string_file = File::open(path)?;
    let strings = BufReader::new(string_file);
    let mut string_mappings = HashMap::new();
    for line in strings.lines().map_while(Result::ok) {
        let string_id = line.split_once(":");
        if let Some((id, string)) = string_id {
            string_mappings.insert(id.parse::<i32>()?, string.to_string());
        }
    }
    Ok(string_mappings)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A successfully loaded tag is inserted under its tag id.
    #[test]
    fn record_tag_inserts_on_success() {
        let mut tags: HashMap<i32, &'static str> = HashMap::new();
        record_tag(&mut tags, "jmad", Ok(Some((42, "animation graph"))));
        assert_eq!(tags.get(&42), Some(&"animation graph"));
    }

    /// A tag that infinite-rs reports as absent (e.g. a debug-only module entry) is a no-op.
    #[test]
    fn record_tag_ignores_absent_tag() {
        let mut tags: HashMap<i32, &'static str> = HashMap::new();
        record_tag(&mut tags, "jmad", Ok(None));
        assert!(tags.is_empty());
    }

    /// The Linux full-dump bug: one tag out of thousands fails to load (observed: a corrupt
    /// `jmad`/`AnimationGraph` tag). `record_tag` must swallow the error and leave the map
    /// untouched instead of propagating it and aborting the rest of the dump.
    #[test]
    fn record_tag_skips_a_failing_tag_instead_of_aborting() {
        let mut tags: HashMap<i32, &'static str> = HashMap::new();
        record_tag(
            &mut tags,
            "jmad",
            Err(anyhow::anyhow!("failed to fill whole buffer")),
        );
        assert!(tags.is_empty());

        // A later, valid tag must still be recorded: one bad tag never poisons the whole map.
        record_tag(&mut tags, "jmad", Ok(Some((7, "later animation graph"))));
        assert_eq!(tags.get(&7), Some(&"later animation graph"));
    }
}
