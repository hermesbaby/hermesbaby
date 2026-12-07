"""The missing docstring"""

################################################################
#                                                              #
#  This file is part of HermesBaby                             #
#                       the software engineer's typewriter     #
#                                                              #
#      https://github.com/hermesbaby                           #
#                                                              #
#  Copyright (c) 2024 Alexander Mann-Wahrenberg (basejumpa)    #
#                                                              #
#  License(s)                                                  #
#                                                              #
#  - MIT for contents used as software                         #
#  - CC BY-SA-4.0 for contents used as method or otherwise     #
#                                                              #
################################################################

import argparse
import base64
import json
import os
import sys
import yaml


PRINCIPAL_KEYS = ("ldap-user", "ldap-group")
OPERATIONS = ("read", "delete")
POLICY_MARKER = "# HermesBaby access policy: "


def normalize_policy(config):
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise ValueError("htaccess.yaml must contain a mapping")

    explicit = any(key in config for key in OPERATIONS)
    legacy = any(key in config for key in PRINCIPAL_KEYS)
    if explicit and legacy:
        raise ValueError("Do not mix legacy ldap-user/ldap-group with read/delete sections")
    if explicit:
        unknown = set(config) - set(OPERATIONS)
        if unknown:
            raise ValueError(f"Unknown operation or setting: {', '.join(map(str, sorted(unknown, key=str)))}")
        sections = {operation: config.get(operation) for operation in OPERATIONS}
    else:
        if config and not legacy:
            raise ValueError(f"Unknown operation or setting: {', '.join(map(str, sorted(config, key=str)))}")
        sections = {"read": {key: config[key] for key in PRINCIPAL_KEYS if key in config}, "delete": None}

    policy = {}
    for operation, section in sections.items():
        if section is None:
            section = {}
        if not isinstance(section, dict):
            raise ValueError(f"{operation} must be a mapping of ldap-user and ldap-group lists")
        unknown = set(section) - set(PRINCIPAL_KEYS)
        if unknown:
            raise ValueError(f"{operation}: unknown principal key(s): {', '.join(map(str, sorted(unknown, key=str)))}")
        policy[operation] = {}
        for key in PRINCIPAL_KEYS:
            names = section.get(key, [])
            if not isinstance(names, list) or any(
                not isinstance(name, str) or not name.strip()
                or any(ord(char) < 32 or ord(char) == 127 for char in name)
                for name in names
            ):
                raise ValueError(f"{operation}.{key} must be a list of non-empty names without control characters")
            policy[operation][key] = sorted(set(names))
    return policy


def policy_from_htaccess(path):
    try:
        with open(path, encoding="utf-8") as file:
            for line in file:
                if line.startswith(POLICY_MARKER):
                    return normalize_policy(json.loads(base64.b64decode(
                        line[len(POLICY_MARKER):].strip(), validate=True
                    )))
    except FileNotFoundError:
        return normalize_policy({})
    except (ValueError, UnicodeError):
        return None
    return None


def render_access_information(policy):
    from jinja2 import Environment, FileSystemLoader

    template = Environment(
        loader=FileSystemLoader(os.path.dirname(__file__)), autoescape=True
    ).get_template("access_information.html.jinja")
    return template.render(
        policy=policy,
        principal_keys=PRINCIPAL_KEYS,
        operations=(("read", "Read permissions (GET/HEAD)"),
                    ("delete", "Deletion permissions (DELETE)")),
    )


def add_access_information(app, pagename, templatename, context, doctree, *, policy_path, master_doc):
    if pagename == master_doc:
        policy = policy_from_htaccess(policy_path)
        if policy is not None:
            context["body"] += render_access_information(policy)


def access_policy_outdated(app, env, added, changed, removed, *, master_doc):
    if app.builder.format == "html" and master_doc in env.found_docs and master_doc not in removed:
        return [master_doc]
    return []


def get_ldap_path(name):
    from pyad import aduser, adgroup

    def validate_arg(value):
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("LDAP principal contains a control character")

    def apache_user_arg(value):
        validate_arg(value)
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def apache_group_expr(value):
        validate_arg(value)
        # ldap-group consumes the whole string expression, including any quotes.
        # Octal escapes preserve literals through config and expression parsing.
        body = value.rstrip(" ")
        return body.translate(str.maketrans({
            "\\": r"\134", '"': r"\042", "'": r"\047", "%": r"\045", "$": r"\044",
        })) + r"\040" * (len(value) - len(body))

    try:
        user = aduser.ADUser.from_cn(name)
        if user and user.dn:
            if "OU=Groups" in user.dn:
                return "group", f"Require ldap-group {apache_group_expr(user.dn)}"
            else:
                return "user", f"Require user {apache_user_arg(name)}"
    except Exception:
        pass

    try:
        group = adgroup.ADGroup.from_cn(name)
        if group and group.dn:
            if "OU=Groups" in group.dn:
                return "group", f"Require ldap-group {apache_group_expr(group.dn)}"
            else:
                return "user", f"Require user {apache_user_arg(name)}"
    except Exception as e:
        print(f"Warning: Could not find entity {name}", file=sys.stderr)
        return None, None

    print(f"Could not determine the type for {name}", file=sys.stderr)
    return None, None


def expand_users(ldap_groups):
    from pyad import adgroup
    print(
        f"Group expansion is enabled. Begin searching for users of the given groups. This may take 1..3 minutes; grab a coffee ...",
        file=sys.stderr,
    )
    all_users = set()
    for group_name in ldap_groups:
        try:
            group = adgroup.ADGroup.from_cn(group_name)
            if group:
                members = group.get_members()
                for member in members:
                    all_users.add(member.cn)
        except Exception as e:
            print(
                f"An error occurred while expanding group {group_name}: {e}",
                file=sys.stderr,
            )
    return sorted(all_users)


def main(names, yaml_file, out_file, expand_file):
    config = {}
    if yaml_file:
        with open(yaml_file, "r", encoding="utf-8") as file:
            config = yaml.safe_load(file)
    policy = normalize_policy(config)
    if names:
        policy["read"]["ldap-user"] = sorted(set(policy["read"]["ldap-user"]) | set(names))
        policy = normalize_policy(policy)

    os.makedirs(os.path.dirname(out_file), exist_ok=True)

    resolved = {}
    for operation in OPERATIONS:
        entries = {"user": set(), "group": set()}
        for name in set(policy[operation]["ldap-user"] + policy[operation]["ldap-group"]):
            type_, ldap_path = get_ldap_path(name)
            if ldap_path and type_ in entries:
                entries[type_].add(ldap_path)
        resolved[operation] = sorted(entries["user"]) + sorted(entries["group"])

    metadata = base64.b64encode(json.dumps(policy, ensure_ascii=False).encode("utf-8")).decode("ascii")
    with open(out_file, "w", encoding="utf-8") as file:
        print(POLICY_MARKER + metadata, file=file)
        print("AuthMerging Off", file=file)
        if not any(resolved.values()):
            print("Require all denied", file=file)
        else:
            print("<RequireAny>", file=file)
            for operation, methods in (("read", "GET HEAD"), ("delete", "DELETE")):
                if resolved[operation]:
                    print("    <RequireAll>", file=file)
                    print(f"        Require method {methods}", file=file)
                    print("        <RequireAny>", file=file)
                    for directive in resolved[operation]:
                        print(f"            {directive}", file=file)
                    print("        </RequireAny>", file=file)
                    print("    </RequireAll>", file=file)
            print("</RequireAny>", file=file)

    print(f"LDAP objects written to {out_file}", file=sys.stderr)

    if expand_file:
        expanded_users = expand_users(policy["read"]["ldap-group"])
        with open(expand_file, "w") as file:
            yaml.dump({"expanded-users": expanded_users}, file)
        print(f"Expanded users written to {expand_file}", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Get LDAP paths for specified Active Directory users or groups."
    )

    parser.add_argument(
        "names",
        type=str,
        nargs="*",
        metavar="N",
        help="List of usernames or group names to check",
    )
    parser.add_argument(
        "--yaml", type=str, help="YAML file specifying ldap-group and ldap-user entries"
    )
    parser.add_argument("--out", help="Output .htaccess file path")
    parser.add_argument(
        "--expand",
        type=str,
        help="Output YAML file to expand all users from ldap groups",
    )

    args = parser.parse_args()
    main(args.names, args.yaml, args.out, args.expand)
