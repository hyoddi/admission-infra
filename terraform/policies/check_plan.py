#!/usr/bin/env python3
"""Project-specific, standard-library-only Terraform plan policies.

P001 restricts every SSH ingress rule to the approved management source.
P002 caps each CloudStack VM root disk at 20 GiB. Incomplete inputs fail closed.
This checker never calls Terraform or changes infrastructure.
"""
import argparse
import copy
import datetime as dt
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import sys

VM_ADDRESSES = {f"cloudstack_instance.{n}" for n in ("app01", "app02", "data01", "lb01", "lb02")}
FIREWALL_ADDRESS = "cloudstack_firewall.ssh"
APPROVED_SSH_SOURCES = [ipaddress.ip_network("10.0.0.10/32")]
SSH_PUBLIC_PORTS = {22, 2201, 2202, 2210, 2211, 2230}
MAX_ROOT_DISK_GIB = 20


class InvalidPlan(ValueError):
    pass


def walk(module):
    if not isinstance(module, dict):
        raise InvalidPlan("Invalid module structure")
    resources = module.get("resources", [])
    children = module.get("child_modules", [])
    if not isinstance(resources, list) or not isinstance(children, list):
        raise InvalidPlan("Invalid module collections")
    for item in resources:
        if not isinstance(item, dict):
            raise InvalidPlan("Invalid resource structure")
        if item.get("mode") == "managed":
            yield item
    for child in children:
        yield from walk(child)


def desired_resources(plan):
    if not isinstance(plan, dict) or str(plan.get("format_version", "")).split(".")[0] != "1":
        raise InvalidPlan("Expected a supported Terraform show -json plan")
    if plan.get("errored") is True or plan.get("complete") is False:
        raise InvalidPlan("An errored or incomplete plan cannot pass")
    values = plan.get("planned_values")
    if not isinstance(values, dict) or not isinstance(values.get("root_module"), dict):
        raise InvalidPlan("planned_values.root_module is required; state/configuration alone is not a plan")
    found = {}
    for item in walk(values["root_module"]):
        address = item.get("address")
        if not isinstance(address, str) or address in found:
            raise InvalidPlan("Missing or duplicate resource address")
        if not isinstance(item.get("values"), dict):
            raise InvalidPlan("Resource values are required")
        found[address] = item
    if not (VM_ADDRESSES | {FIREWALL_ADDRESS}) <= found.keys():
        raise InvalidPlan("Use the full project plan; required VM/firewall resources are missing")
    if any(found[a].get("type") != "cloudstack_instance" for a in VM_ADDRESSES):
        raise InvalidPlan("VM resource type mismatch")
    if found[FIREWALL_ADDRESS].get("type") != "cloudstack_firewall":
        raise InvalidPlan("Firewall resource type mismatch")
    return found


def unknown_fields(plan, address):
    for item in plan.get("resource_changes", []):
        if item.get("address") == address:
            return item.get("change", {}).get("after_unknown", {})
    return {}


def contains_unknown(value):
    if value is True:
        return True
    if isinstance(value, dict):
        return any(contains_unknown(v) for v in value.values())
    if isinstance(value, list):
        return any(contains_unknown(v) for v in value)
    return False


def port_ranges(values):
    if not isinstance(values, list) or not values:
        raise InvalidPlan("TCP port ranges must be known and nonempty")
    result = []
    for value in values:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", str(value))
        if not m:
            raise InvalidPlan("Unrecognized port range")
        lo, hi = int(m[1]), int(m[2] or m[1])
        if not 1 <= lo <= hi <= 65535:
            raise InvalidPlan("Invalid port range")
        result.append((lo, hi))
    return result


def evaluate(plan):
    resources = desired_resources(plan)
    problems = []
    ssh_rule_count = 0
    ports = set(SSH_PUBLIC_PORTS)

    def deny(policy, address, message):
        problems.append({"policy": policy, "resource": address, "message": message})

    # Infer additional public SSH ports from the desired port-forward definitions.
    for address, resource in resources.items():
        if resource.get("type") != "cloudstack_port_forward":
            continue
        unknown = unknown_fields(plan, address)
        if unknown is True or (isinstance(unknown, dict) and contains_unknown(unknown.get("forward"))):
            deny("P001", address, "Port-forward attributes are unknown")
            continue
        for forward in resource["values"].get("forward") or []:
            if forward.get("private_port") == 22:
                public = forward.get("public_port")
                if type(public) is not int or not 1 <= public <= 65535:
                    deny("P001", address, "Public SSH port is unknown or invalid")
                else:
                    ports.add(public)

    for address, resource in resources.items():
        values, kind = resource["values"], resource.get("type")
        if kind == "cloudstack_firewall":
            unknown = unknown_fields(plan, address)
            if unknown is True or (isinstance(unknown, dict) and contains_unknown(unknown.get("rule"))):
                deny("P001", address, "Firewall rule attributes are unknown")
                continue
            rules = values.get("rule")
            if not isinstance(rules, list) or not rules:
                deny("P001", address, "Firewall rules are absent or unknown")
                continue
            for rule in rules:
                if not isinstance(rule, dict):
                    deny("P001", address, "Invalid firewall rule")
                    continue
                protocol = rule.get("protocol")
                if protocol not in ("tcp", "udp", "icmp", "all"):
                    deny("P001", address, "Firewall protocol is unknown")
                    continue
                if protocol not in ("tcp", "all"):
                    continue
                try:
                    ranges = [(1, 65535)] if protocol == "all" else port_ranges(rule.get("ports"))
                except InvalidPlan:
                    deny("P001", address, "Cannot determine permitted TCP ports")
                    continue
                if not any(lo <= port <= hi for lo, hi in ranges for port in ports):
                    continue
                ssh_rule_count += 1
                sources = rule.get("cidr_list")
                if not isinstance(sources, list) or not sources:
                    deny("P001", address, "SSH sources are absent or unknown")
                    continue
                for source in sources:
                    try:
                        network = ipaddress.ip_network(source, strict=False)
                        allowed = any(network.version == approved.version and network.subnet_of(approved)
                                      for approved in APPROVED_SSH_SOURCES)
                    except (ValueError, TypeError):
                        allowed = False
                    if not allowed:
                        deny("P001", address, "SSH ingress exceeds the approved management source")
        elif kind == "cloudstack_instance":
            unknown = unknown_fields(plan, address)
            size = values.get("root_disk_size")
            size_unknown = unknown is True or (isinstance(unknown, dict) and contains_unknown(unknown.get("root_disk_size")))
            if size_unknown or type(size) is not int or not 1 <= size <= MAX_ROOT_DISK_GIB:
                deny("P002", address, "Root disk must be known and between 1 and 20 GiB")
    if not ssh_rule_count:
        deny("P001", FIREWALL_ADDRESS, "No verifiable SSH ingress rule was found")
    return {"passed": not problems, "policies": ["P001", "P002"],
            "checked_vm_count": sum(r.get("type") == "cloudstack_instance" for r in resources.values()),
            "checked_ssh_rule_count": ssh_rule_count, "violations": problems}


def export_input(plan, source_sha256):
    """Only policy inputs; never export variables, credentials, IDs or other state."""
    resources = desired_resources(plan)
    selected = []
    keys = {"cloudstack_instance": ("root_disk_size",), "cloudstack_firewall": ("rule",),
            "cloudstack_port_forward": ("forward",)}
    for address, item in resources.items():
        kind = item.get("type")
        if kind not in keys:
            continue
        values = {}
        if kind == "cloudstack_instance":
            values["root_disk_size"] = item["values"].get("root_disk_size")
        elif kind == "cloudstack_firewall":
            rules = item["values"].get("rule")
            values["rule"] = ([{k: rule.get(k) for k in ("protocol", "ports", "cidr_list")}
                               for rule in rules] if isinstance(rules, list) else None)
        else:
            forwards = item["values"].get("forward")
            values["forward"] = ([{k: row.get(k) for k in ("private_port", "public_port")}
                                  for row in forwards] if isinstance(forwards, list) else None)
        selected.append({"address": address, "mode": "managed", "type": kind, "values": values})
    changes = []
    for item in selected:
        unknown = unknown_fields(plan, item["address"])
        relevant = ({k: unknown[k] for k in keys[item["type"]] if k in unknown}
                    if isinstance(unknown, dict) else unknown)
        if contains_unknown(relevant):
            changes.append({"address": item["address"], "change": {"after_unknown": relevant}})
    return {"format_version": plan["format_version"], "terraform_version": plan.get("terraform_version"),
            "planned_values": {"root_module": {"resources": selected}}, "resource_changes": changes,
            "_policy_export": {"source_sha256": source_sha256, "scope": "selected policy fields only; not a full Terraform plan"}}


def exercises(selected):
    """Mutate copied policy inputs, never Terraform files or infrastructure."""
    cases = []
    for label, policy in [("world-open-ssh", "P001"), ("oversized-root-disk", "P002")]:
        changed = copy.deepcopy(selected)
        resources = desired_resources(changed)
        if policy == "P001":
            resources[FIREWALL_ADDRESS]["values"]["rule"][0]["cidr_list"] = ["0.0.0.0/0"]
        else:
            resources["cloudstack_instance.app01"]["values"]["root_disk_size"] = 21
        result = evaluate(changed)
        if result["passed"] or policy not in {r["policy"] for r in result["violations"]}:
            raise InvalidPlan("Expected negative policy test was not rejected")
        cases.append((label, changed, result))
    return cases


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--evidence-kind", choices=["terraform_plan", "synthetic_fixture"], required=True)
    p.add_argument("--exercise", action="store_true")
    args = p.parse_args()
    try:
        raw = args.plan.read_bytes()
        plan = json.loads(raw.decode("utf-8-sig"))
        result = evaluate(plan)
        result.update(evidence_kind=args.evidence_kind, input_sha256=hashlib.sha256(raw).hexdigest(),
                      checked_at_utc=dt.datetime.now(dt.timezone.utc).isoformat())
        save(args.output, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result["passed"]:
            return 2
        selected = export_input(plan, result["input_sha256"])
        save(args.output.parent / "policy-input.selected.json", selected)
        if args.exercise:
            for label, changed, outcome in exercises(selected):
                outcome.update(evidence_kind="mutated_policy_input", expected_rejection=True,
                               original_input_sha256=result["input_sha256"])
                save(args.output.parent / (label + ".input.json"), changed)
                save(args.output.parent / (label + ".result.json"), outcome)
                print("EXPECTED_REJECTION: " + label + " -> " + ",".join(sorted({v["policy"] for v in outcome["violations"]})))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("POLICY_INPUT_ERROR: cannot verify this plan; no approval given", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
