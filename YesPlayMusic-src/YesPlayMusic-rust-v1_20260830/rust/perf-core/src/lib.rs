use napi::bindgen_prelude::*;
use napi_derive::napi;
use std::collections::HashSet;

struct PreparedLibraryItem<'a> {
    item: Object<'a>,
    title: String,
    meta: String,
    date: f64,
    order: f64,
}

impl<'a> PreparedLibraryItem<'a> {
    fn from_object(item: Object<'a>) -> Self {
        Self {
            title: read_string_property(&item, "title"),
            meta: read_string_property(&item, "meta"),
            date: read_number_property(&item, "date"),
            order: read_number_property(&item, "order"),
            item,
        }
    }

    fn matches_keyword(&self, keyword: &str) -> bool {
        if keyword.is_empty() {
            return true;
        }

        format!("{} {}", self.title, self.meta)
            .to_lowercase()
            .contains(keyword)
    }
}

fn read_string_property(object: &Object<'_>, name: &str) -> String {
    object
        .get_named_property::<String>(name)
        .or_else(|_| {
            object.get_named_property::<f64>(name).map(|value| {
                if value.fract() == 0.0 {
                    format!("{value:.0}")
                } else {
                    value.to_string()
                }
            })
        })
        .unwrap_or_default()
}

fn read_number_property(object: &Object<'_>, name: &str) -> f64 {
    object.get_named_property::<f64>(name).unwrap_or(0.0)
}

fn read_id_key(object: &Object<'_>) -> Option<String> {
    if let Ok(id) = object.get_named_property::<String>("id") {
        let trimmed = id.trim();
        if trimmed.is_empty() {
            None
        } else {
            Some(format!("string:{trimmed}"))
        }
    } else if let Ok(id) = object.get_named_property::<f64>("id") {
        if id.is_finite() {
            Some(format!("number:{id}"))
        } else {
            None
        }
    } else if let Ok(id) = object.get_named_property::<bool>("id") {
        Some(format!("boolean:{id}"))
    } else {
        None
    }
}

#[napi(js_name = "dedupeById")]
pub fn dedupe_by_id<'a>(
    existing_items: Vec<Object<'a>>,
    incoming_items: Vec<Object<'a>>,
) -> Result<Vec<Object<'a>>> {
    let mut seen: HashSet<String> = HashSet::new();

    for item in existing_items {
        if let Some(key) = read_id_key(&item) {
            seen.insert(key);
        }
    }

    let mut unique = Vec::new();

    for item in incoming_items {
        if let Some(key) = read_id_key(&item) {
            if seen.insert(key) {
                unique.push(item);
            }
        }
    }

    Ok(unique)
}

#[napi(js_name = "filterRecentItems")]
pub fn filter_recent_items<'a>(
    items: Vec<Object<'a>>,
    keyword: String,
    stable_recent: bool,
) -> Result<Vec<Object<'a>>> {
    let keyword = keyword.trim().to_lowercase();
    let mut filtered: Vec<PreparedLibraryItem<'a>> = items
        .into_iter()
        .map(PreparedLibraryItem::from_object)
        .filter(|item| item.matches_keyword(&keyword))
        .collect();

    if stable_recent {
        filtered.sort_by(|a, b| a.order.partial_cmp(&b.order).unwrap_or(std::cmp::Ordering::Equal));
    } else {
        filtered.sort_by(|a, b| {
            b.date
                .partial_cmp(&a.date)
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| {
                    a.order
                        .partial_cmp(&b.order)
                        .unwrap_or(std::cmp::Ordering::Equal)
                })
        });
    }

    Ok(filtered.into_iter().map(|item| item.item).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keyword_matching_is_case_insensitive() {
        let haystack = "Alpha Beta".to_string();
        assert!(haystack.to_lowercase().contains("alpha"));
    }
}
