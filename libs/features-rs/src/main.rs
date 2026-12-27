use std::collections::{BTreeMap, HashMap, HashSet};
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufRead, BufReader, BufWriter, Write};

use serde::Deserialize;
use serde_json::Value;

const HEADER: &str = "window_id,n_requests,n_secret_reads,n_secret_lists,n_distinct_secrets,n_distinct_namespaces,n_403,ratio_403,new_ip,new_user_agent,rbac_sensitive_held,rbac_share_used,rbac_first_use";
const PREFIX: &str = "system:serviceaccount:";

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Event {
    #[serde(rename = "auditID")]
    audit_id: String,
    stage: String,
    verb: String,
    user: User,
    #[serde(rename = "sourceIPs", default)]
    source_ips: Vec<String>,
    #[serde(default)]
    user_agent: String,
    #[serde(default)]
    object_ref: ObjectRef,
    #[serde(default)]
    response_status: ResponseStatus,
    request_received_timestamp: String,
}

#[derive(Deserialize)]
struct User {
    username: String,
}

#[derive(Deserialize, Default)]
#[serde(default)]
struct ObjectRef {
    resource: String,
    namespace: String,
    name: String,
}

#[derive(Deserialize, Default)]
#[serde(default)]
struct ResponseStatus {
    code: Value,
}

#[derive(Deserialize, Clone, PartialEq, Eq, Hash)]
struct Right {
    verb: String,
    namespace: String,
}

type Rbac = HashMap<String, HashSet<Right>>;

impl Event {
    fn account(&self) -> &str {
        self.user.username.strip_prefix(PREFIX).unwrap_or("")
    }

    fn is_refused(&self) -> bool {
        self.response_status.code == 403 || self.response_status.code == "403"
    }

    fn is_secret(&self, verb: &str) -> bool {
        self.object_ref.resource == "secrets" && self.verb == verb
    }

    fn used_right(&self, rights: &HashSet<Right>) -> Option<Right> {
        if self.object_ref.resource != "secrets" || self.is_refused() {
            return None;
        }
        [self.object_ref.namespace.as_str(), "*"]
            .into_iter()
            .map(|namespace| Right {
                verb: self.verb.clone(),
                namespace: namespace.to_string(),
            })
            .find(|right| rights.contains(right))
    }
}

fn read_events(path: &str, rbac: &Rbac) -> Result<Vec<Event>, Box<dyn Error>> {
    let mut events = Vec::new();
    let mut seen = HashSet::new();
    let mut unreadable = 0;
    for line in BufReader::new(File::open(path)?).lines() {
        let Ok(event) = serde_json::from_str::<Event>(&line?) else {
            unreadable += 1;
            continue;
        };
        if event.stage == "ResponseComplete"
            && rbac.contains_key(event.account())
            && seen.insert(event.audit_id.clone())
        {
            events.push(event);
        }
    }
    events.sort_by(|a, b| {
        (&a.request_received_timestamp, &a.audit_id)
            .cmp(&(&b.request_received_timestamp, &b.audit_id))
    });
    eprintln!("{} événements gardés, {unreadable} lignes illisibles", events.len());
    Ok(events)
}

fn compute(events: &[Event], rbac: &Rbac) -> Vec<String> {
    let mut windows: BTreeMap<(String, &str), Vec<&Event>> = BTreeMap::new();
    for event in events {
        let minute = format!("{}:00Z", &event.request_received_timestamp[..16]);
        windows.entry((minute, event.account())).or_default().push(event);
    }

    let mut seen_ips = HashSet::new();
    let mut seen_agents = HashSet::new();
    let mut seen_rights = HashSet::new();
    let mut rows = Vec::new();

    for ((minute, account), group) in &windows {
        let rights = &rbac[*account];
        let mut reads = 0;
        let mut lists = 0;
        let mut refused = 0;
        let mut secrets = HashSet::new();
        let mut namespaces = HashSet::new();
        let mut used = HashSet::new();
        let mut new_ip = false;
        let mut new_agent = false;
        let mut first_use = false;

        for event in group {
            let target = &event.object_ref;
            if event.is_secret("get") {
                reads += 1;
                secrets.insert((&target.namespace, &target.name));
            }
            lists += event.is_secret("list") as usize;
            refused += event.is_refused() as usize;
            if !target.namespace.is_empty() {
                namespaces.insert(&target.namespace);
            }
            let ip = event.source_ips.first().cloned().unwrap_or_default();
            new_ip |= seen_ips.insert((*account, ip));
            new_agent |= seen_agents.insert((*account, &event.user_agent));
            if let Some(right) = event.used_right(rights) {
                first_use |= seen_rights.insert((*account, right.clone()));
                used.insert(right);
            }
        }

        let total = group.len();
        let ratio = refused as f64 / total as f64;
        let share = if rights.is_empty() {
            0.0
        } else {
            used.len() as f64 / rights.len() as f64
        };
        rows.push(format!(
            "{account}:{minute},{total},{reads},{lists},{},{},{refused},{ratio:.4},{},{},{},{share:.4},{}",
            secrets.len(),
            namespaces.len(),
            new_ip as u8,
            new_agent as u8,
            rights.len(),
            first_use as u8,
        ));
    }
    rows
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().collect();
    let [_, events_path, rbac_path, output_path] = args.as_slice() else {
        return Err("usage : features <events.jsonl> <rbac.json> <features.csv>".into());
    };
    let rbac: Rbac = serde_json::from_str(&fs::read_to_string(rbac_path)?)?;
    let events = read_events(events_path, &rbac)?;
    let rows = compute(&events, &rbac);

    let mut output = BufWriter::new(File::create(output_path)?);
    writeln!(output, "{HEADER}")?;
    for row in &rows {
        writeln!(output, "{row}")?;
    }
    output.flush()?;
    eprintln!("{} fenêtres écrites", rows.len());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_hand_checked_example() {
        let rbac = serde_json::from_str(include_str!("../tests/example/rbac.json")).unwrap();
        let events = read_events("tests/example/events.jsonl", &rbac).unwrap();
        let expected: Vec<&str> = include_str!("../tests/example/expected.csv").lines().collect();
        assert_eq!(HEADER, expected[0]);
        assert_eq!(compute(&events, &rbac), expected[1..]);
    }
}
