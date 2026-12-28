"""Exercise only the local centers demo via its public HTTP API."""
import argparse
import http.client
import json
import re
import sys
import uuid


def check(condition, message):
    if not condition:
        raise ValueError(message)


def segment(value):
    check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_~-][A-Za-z0-9_.~-]*", value),
          "非法资源 ID")
    return value


class Demo:
    def __init__(self, base):
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", base)
        check(match and int(match[1]) <= 65535, "仅接受 http://127.0.0.1:端口")
        self.port = int(match[1])

    def request(self, path, body=None, *, error=None):
        # Direct connections ignore proxy settings and never follow redirects.
        if body is not None:
            self.health()
        method = "GET" if body is None else "POST"
        label = f"{method} {path}"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, "/api/centers/" + path,
                         None if body is None else json.dumps(body).encode(),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            status = response.status
            expected = error or ((200, 201) if method == "POST" else (200,))
            check(status in expected, f"{label} HTTP {status}，期望 {expected}")
            data = json.loads(response.read().decode("utf-8"))
        finally:
            conn.close()
        check(isinstance(data, dict) and data.get("ok") is (error is None), label + " ok")
        if error:
            reason = data.get("error")
            check(isinstance(reason, str) and re.search(r"[\u4e00-\u9fff]", reason),
                  label + " 缺少中文错误原因")
        return data

    def health(self):
        data = self.request("health")
        check(data.get("sandbox") is True and data.get("demo") is True,
              "拒绝操作非隔离演示库")


GOOD = ["real-1", "real-2", "real-3", "real-copy", "sim-1", "sim-2"]
INVALID = (400, 403, 404, 409, 422)


def quota(detail, real, synthetic):
    expected = dict(real=real, synthetic=synthetic, gap=4-real-synthetic,
                    real_needed=3-real, synthetic_remaining=1-synthetic)
    check(detail["quota"] == expected, f"配额错误，期望 {expected}，收到 {detail['quota']}")


def run(base):
    demo = Demo(base)
    demo.health()
    call = demo.request
    collection = "requirements"

    def create():
        req = dict(project="centers-qa", demand_id=uuid.uuid4().hex, revision="1",
                   line_id="1", country="RO", target="交通标牌", scene="前视",
                   quantity=4, min_real_pct=75, max_synthetic_pct=25,
                   acceptance="内部复核", output_format="JSON", owner="QA", deadline="2099-12-31")
        detail = call(collection, {"requirement": req})
        check(all(detail["requirement"][k] == v for k, v in req.items()), "创建内容错误")
        check(detail["version"] == 1 and detail["manifest_id"] is None
              and not detail["manifests"], "新需求状态错误")
        items = detail["items"]
        check(sorted(i["id"] for i in items) == sorted(GOOD + ["sim-blocked", "unreadable"])
              and all(i["decision"] == "pending" and i["selected"] is False for i in items),
              "演示库存或初始复核异常")
        return collection + "/" + segment(detail["id"]), detail, req

    path, current, req = create()
    other, untouched, _ = create()
    check(other != path, "不同需求 ID 相同")
    check(call(collection, {"requirement": req}) == current, "重复创建不幂等")
    call(collection, {"requirement": dict(req, quantity=5)}, error=(409,))
    check(call(path) == current, "创建冲突改变原需求")

    def write(action, *, error=None, **fields):
        nonlocal current
        body = {"version": current["version"], **fields}
        result = call(path + "/" + action, body, error=error)
        if error:
            check(call(path) == current, action + " 拒绝后状态改变")
        else:
            check(result["id"] == current["id"] and call(path) == result,
                  action + " 详情不一致")
            current = result

    approve = dict(reviewer="QA", note="验收", decision="approved")
    write("freeze", error=INVALID)
    for bad in ("unknown", "other-country"):
        write("select", ids=["real-1", bad], error=INVALID)
    write("select", ids=GOOD + ["sim-blocked", "unreadable"])
    for bad in ("sim-blocked", "unreadable"):
        write("review", ids=[bad], error=INVALID, **approve)
    write("select", ids=GOOD)
    write("review", ids=GOOD, **approve)
    check(current["selected_count"] == current["approved_count"] == 6, "选择或批准数错误")
    quota(current, 3, 1)
    withdraw = dict(approve, decision="withdrawn", ids=["real-2"])
    for action, fields in [("select", {"ids": []}), ("review", withdraw), ("freeze", {})]:
        write(action, version=1, error=(409,), **fields)

    def snapshot(count):
        suffix = "/manifests/" + segment(current["manifest_id"])
        data = call(path + suffix)
        rows = data["items"]
        check(data["training_eligible"] is False and data["quota"] == current["quota"]
              and data["manifest_id"] == current["manifest_id"]
              and data["requirement"] == current["requirement"], "清单元数据错误")
        check(len(rows) == len({r["image_sha256"] for r in rows}) == count
              and sum(r["origin"] == "real" for r in rows) == count - 1
              and sum(r["origin"] == "synthetic" for r in rows) == 1
              and all(r["decision"] == "approved" and r["review_id"] for r in rows)
              and {r["id"] for r in rows} == {i["id"] for i in current["items"] if i["included"]},
              "快照入选内容错误")
        return suffix, data

    write("freeze")
    suffix, first = snapshot(4)
    history = current["manifests"]
    write("freeze")
    check(len(history) == 1 and current["manifests"] == history
          and current["manifest_id"] == first["manifest_id"], "重复冻结产生新快照")
    call(other + suffix, error=INVALID)
    write("review", **withdraw)
    quota(current, 2, 1)
    check(any(i["id"] == "real-2" and i["decision"] == "withdrawn" and not i["included"]
              for i in current["items"]), "撤回未生效")
    write("freeze")
    quota(current, 2, 1)
    new_suffix, _ = snapshot(3)
    check(new_suffix != suffix and len(current["manifests"]) == 2
          and call(path + suffix) == first, "历史快照改变")
    check(call(other) == untouched, "跨需求状态污染")
    for detail in (current, untouched):
        summaries = [s for s in call(collection)["items"] if s["id"] == detail["id"]]
        check(len(summaries) == 1 and all(summaries[0][k] == detail[k] for k in
              ("requirement", "version", "quota", "selected_count", "approved_count", "manifest_id")),
              "列表摘要不一致")
    return current["id"], untouched["id"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    try:
        print("验收通过", *run(parser.parse_args().base))
    except (ValueError, KeyError, IndexError, TypeError, OSError, http.client.HTTPException) as exc:
        sys.exit(f"验收失败 {exc}")
