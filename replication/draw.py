"""Generate an ordered manifest for a second draw on the same 16 scenes."""
import random
import design as d


def jobs(m):
    subset = sorted((j for j in d.jobs_for(m)
                     if j["arm"] == "both" and not d.old(d.BYID[j["id"]])),
                    key=lambda j: j["key"])
    random.Random(26012604).shuffle(subset)
    assert len(subset) == 128
    return subset


def manifest():
    return "".join(d.dump({"key": j["key"], "sha": d.sha(d.request(j))}) + "\n"
                   for m in d.MODELS for j in jobs(m))


if __name__ == "__main__":
    print(manifest(), end="")
