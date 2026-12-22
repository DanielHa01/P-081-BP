"""Dispatch speech clips and stateful journeys within one release run."""

def dispatch(request, call):
    if request["action"] == "preflight":
        drivers = {name: call(name, request) for name in ("stt", "journey")}
        speech, journey = drivers.values()
        if (speech["runtime"] != journey["runtime"]
                or speech["environment"] != journey["environment"]
                or any(journey["provider_profile"].get(k) != v for k, v in speech["provider_profile"].items())):
            raise ValueError("Incompatible product builds or STT configuration")
        return {**journey, "qa_isolated": all(item["qa_isolated"] for item in drivers.values()),
                "quota_enforced": all(item["quota_enforced"] for item in drivers.values()),
                "budget_dimensions": sorted(set(speech["budget_dimensions"] + journey["budget_dimensions"])),
                "qa_conditions": {name: item["qa_conditions"] for name, item in drivers.items()},
                "case_modes": {"speech": speech["modes"], "journey": journey["modes"]}}
    if request["action"] != "attempt":
        raise ValueError("Unsupported suite action")
    name = "stt" if "reference_text" in request["case"] else "journey"
    conditions = request["qa_conditions"][name]
    pre = call(name, {"action": "preflight", "environment": request["environment"]})
    expected = request["release"]
    profile = pre["provider_profile"]
    if (pre["runtime"] != expected["builds"] or conditions != pre["qa_conditions"]
            or any(expected["provider_profile"].get(k) != v for k, v in profile.items())):
        raise ValueError("Product or QA conditions changed before attempt")
    dims = ["attempts", *pre["budget_dimensions"]]
    result = call(name, {**request, "qa_conditions": conditions, "release": {**expected, "provider_profile": profile},
                         "reservation": {k: request["reservation"][k] for k in dims}})
    if result["provider_profile"] != profile or result["runtime"] != pre["runtime"]:
        raise ValueError("Product changed during attempt")
    usage = result["usage"]
    if set(usage) != set(dims):
        raise ValueError("Incomplete driver usage")
    return {**result, "provider_profile": expected["provider_profile"],
            "usage": {k: usage.get(k, 0) for k in request["reservation"]}}
