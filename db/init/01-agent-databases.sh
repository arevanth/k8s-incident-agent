#!/bin/bash
# One database and one user per agent. Each user can only touch its own database.
set -euo pipefail
for agent in workload network infra; do
  var="$(echo "$agent" | tr a-z A-Z)_DB_PASSWORD"
  mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
CREATE DATABASE IF NOT EXISTS ${agent}_agent;
CREATE USER IF NOT EXISTS '${agent}'@'%' IDENTIFIED BY '${!var}';
GRANT ALL PRIVILEGES ON ${agent}_agent.* TO '${agent}'@'%';
SQL
done
