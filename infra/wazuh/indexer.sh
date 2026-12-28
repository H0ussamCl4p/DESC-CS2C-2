set -e
export JAVA_HOME=/usr/share/wazuh-indexer/jdk
hash() {
  bash /usr/share/wazuh-indexer/plugins/opensearch-security/tools/hash.sh -env "$1" | tail -n 1
}
cat > /usr/share/wazuh-indexer/config/opensearch-security/internal_users.yml <<EOF
_meta:
  type: internalusers
  config_version: 2
admin:
  hash: "$(hash ADMIN_PASSWORD)"
  reserved: true
  backend_roles: [admin]
kibanaserver:
  hash: "$(hash DASHBOARD_PASSWORD)"
  reserved: true
equipe:
  hash: "$(hash TEAM_PASSWORD)"
  reserved: true
  backend_roles: [kibanauser, readall]
EOF
exec /entrypoint.sh opensearchwrapper
