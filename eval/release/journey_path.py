"""One branching policy shared by the journey driver and release scorer."""


def next_index(turns, index, observed, by_id):
    branches = turns[index].get("next_by_reply", {})
    if branches:
        kind = observed.get("reply_kind")
        if not kind:
            raise ValueError("Missing observed reply kind at branch")
        if kind in branches:
            target = branches[kind]
            return None if target is None else by_id[target]
    return index + 1 if index + 1 < len(turns) else None


def matched_branch(case, observed):
    """Return visited labels in wire order and whether termination was proved."""
    turns = case["turns"]
    by_id = {turn["id"]: i for i, turn in enumerate(turns)}
    path = []
    index = 0
    for visit in range(case["max_turns"]):
        label = turns[index]
        if visit >= len(observed):
            path.append((label, {}))
            return path, None
        actual = observed[visit]
        if actual.get("turn_id") != label["id"]:
            path.append((label, {}))
            return path, False
        path.append((label, actual))
        try:
            index = next_index(turns, index, actual.get("observed", {}), by_id)
        except ValueError:
            return path, None
        if index is None:
            return path, visit + 1 == len(observed)
    return path, False
