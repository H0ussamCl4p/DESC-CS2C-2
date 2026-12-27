#include <algorithm>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "simdjson.h"

using simdjson::dom::element;
using Right = std::pair<std::string, std::string>;
using Rbac = std::unordered_map<std::string, std::set<Right>>;

const std::string HEADER =
    "window_id,n_requests,n_secret_reads,n_secret_lists,n_distinct_secrets,"
    "n_distinct_namespaces,n_403,ratio_403,new_ip,new_user_agent,"
    "rbac_sensitive_held,rbac_share_used,rbac_first_use";
const std::string PREFIX = "system:serviceaccount:";

struct Event {
    std::string audit_id, account, verb, ip, agent, timestamp;
    std::string resource, target_namespace, name;
    bool refused = false;

    bool is_secret(std::string_view wanted) const {
        return resource == "secrets" && verb == wanted;
    }
};

std::string text(const element& parent, const char* key) {
    std::string_view value;
    return parent[key].get(value) ? "" : std::string(value);
}

bool is_refused(const element& json) {
    element code;
    if (json["responseStatus"]["code"].get(code)) return false;
    int64_t number;
    if (!code.get(number)) return number == 403;
    std::string_view word;
    return !code.get(word) && word == "403";
}

std::vector<Event> read_events(const char* path, const Rbac& rbac) {
    std::vector<Event> events;
    std::unordered_set<std::string> seen;
    simdjson::dom::parser parser;
    std::ifstream file(path);
    if (!file) throw std::runtime_error("fichier illisible");
    std::string line;
    size_t unreadable = 0;
    while (std::getline(file, line)) {
        element json;
        if (parser.parse(line).get(json)) {
            unreadable++;
            continue;
        }
        if (text(json, "stage") != "ResponseComplete") continue;
        element user, target, ips;
        if (json["user"].get(user)) continue;
        std::string username = text(user, "username");
        if (!username.starts_with(PREFIX)) continue;

        Event event;
        event.account = username.substr(PREFIX.size());
        if (!rbac.contains(event.account)) continue;
        event.audit_id = text(json, "auditID");
        if (!seen.insert(event.audit_id).second) continue;
        event.verb = text(json, "verb");
        event.agent = text(json, "userAgent");
        event.timestamp = text(json, "requestReceivedTimestamp");
        std::string_view ip;
        if (!json["sourceIPs"].at(0).get(ip)) event.ip = ip;
        if (!json["objectRef"].get(target)) {
            event.resource = text(target, "resource");
            event.target_namespace = text(target, "namespace");
            event.name = text(target, "name");
        }
        event.refused = is_refused(json);
        events.push_back(std::move(event));
    }
    std::sort(events.begin(), events.end(), [](const Event& a, const Event& b) {
        return std::tie(a.timestamp, a.audit_id) < std::tie(b.timestamp, b.audit_id);
    });
    std::cerr << events.size() << " événements gardés, " << unreadable << " lignes illisibles\n";
    return events;
}

Rbac read_rbac(const char* path) {
    Rbac rbac;
    simdjson::dom::parser parser;
    element root = parser.load(path);
    for (auto [account, rights] : root.get_object()) {
        auto& held = rbac[std::string(account)];
        for (element right : rights.get_array()) {
            held.emplace(text(right, "verb"), text(right, "namespace"));
        }
    }
    return rbac;
}

const Right* used_right(const Event& event, const std::set<Right>& rights) {
    if (event.resource != "secrets" || event.refused) return nullptr;
    for (const std::string& target : {event.target_namespace, std::string("*")}) {
        auto found = rights.find({event.verb, target});
        if (found != rights.end()) return &*found;
    }
    return nullptr;
}

std::vector<std::string> compute(const std::vector<Event>& events, const Rbac& rbac) {
    std::map<std::pair<std::string, std::string>, std::vector<const Event*>> windows;
    for (const Event& event : events) {
        windows[{event.timestamp.substr(0, 16) + ":00Z", event.account}].push_back(&event);
    }

    std::set<std::pair<std::string, std::string>> seen_ips, seen_agents;
    std::set<std::pair<std::string, Right>> seen_rights;
    std::vector<std::string> rows;

    for (const auto& [key, group] : windows) {
        const auto& [minute, account] = key;
        const auto& rights = rbac.at(account);
        size_t reads = 0, lists = 0, refused = 0;
        std::set<std::pair<std::string, std::string>> secrets;
        std::set<std::string> namespaces;
        std::set<Right> used;
        bool new_ip = false, new_agent = false, first_use = false;

        for (const Event* event : group) {
            if (event->is_secret("get")) {
                reads++;
                secrets.emplace(event->target_namespace, event->name);
            }
            lists += event->is_secret("list");
            refused += event->refused;
            if (!event->target_namespace.empty()) namespaces.insert(event->target_namespace);
            new_ip |= seen_ips.emplace(account, event->ip).second;
            new_agent |= seen_agents.emplace(account, event->agent).second;
            if (const Right* right = used_right(*event, rights)) {
                first_use |= seen_rights.emplace(account, *right).second;
                used.insert(*right);
            }
        }

        double ratio = double(refused) / group.size();
        double share = rights.empty() ? 0 : double(used.size()) / rights.size();
        char values[256];
        std::snprintf(values, sizeof values, ",%zu,%zu,%zu,%zu,%zu,%zu,%.4f,%d,%d,%zu,%.4f,%d",
                      group.size(), reads, lists, secrets.size(), namespaces.size(), refused,
                      ratio, new_ip, new_agent, rights.size(), share, first_use);
        rows.push_back(account + ":" + minute + values);
    }
    return rows;
}

int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "usage : features-cpp <events.jsonl> <rbac.json> <features.csv>\n";
        return 1;
    }
    Rbac rbac = read_rbac(argv[2]);
    std::vector<std::string> rows = compute(read_events(argv[1], rbac), rbac);
    std::ofstream output(argv[3]);
    output << HEADER << "\n";
    for (const std::string& row : rows) output << row << "\n";
    std::cerr << rows.size() << " fenêtres écrites\n";
    return output.good() ? 0 : 1;
}
