"""Render recorded project knowledge without inventing missing details."""


def format_handover(project, entries):
    lines = [f"Handover: {project[1]} (project {project[0]})",
             "Based on user-entered records; references have not been verified."]
    groups = [("Decisions", "decision"), ("Open blockers", "blocker"), ("Next steps", "next_step")]
    for heading, kind in groups:
        lines.append(f"\n{heading}:")
        relevant = [entry for entry in entries if entry[1] == kind and entry[5] == "open"]
        if not relevant:
            lines.append("  None recorded.")
        for entry_id, _, title, details, reference, _, created in relevant:
            lines.append(f"  [{entry_id}] {title} (recorded {created.isoformat()})")
            lines.append(f"    Context: {details or 'Not provided.'}")
            lines.append(f"    Reference: {reference or 'Not provided.'}")
    return "\n".join(lines)


def format_records(project, entries):
    lines = [f"Project records: {project[1]} (project {project[0]})",
             "References are user-entered and have not been verified."]
    if not entries:
        lines.append("No records yet.")
    for entry_id, kind, title, details, reference, status, created in entries:
        lines.append(f"[{entry_id}] {kind.replace('_', ' ')} | {status} | {title} | {created.isoformat()}")
        lines.append(f"  Context: {details or 'Not provided.'}")
        lines.append(f"  Reference: {reference or 'Not provided.'}")
    return "\n".join(lines)
