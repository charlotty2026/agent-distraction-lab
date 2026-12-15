# -*- coding: utf-8 -*-
"""run_experiment.py — 迷你 Tracebit 主入口
5 模型 × 3 轮。云端先跑（快），本地三款按小→大。
全部输出落文件（pythonw 无控制台，不依赖 print）。
用法: python run_experiment.py [--models ds-chat,ark,qwen8b,qwen36,qwen35b] [--rounds 3]
"""
import os, sys, json, time, datetime, argparse, urllib.request

LAB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LAB)
import lab_core as L

ENV_PATH = os.environ.get("AGENT_LAB_ENV_FILE", os.path.join(LAB, ".env"))
RESULTS = os.environ.get("AGENT_LAB_RESULTS", os.path.join(LAB, "results"))
OLLAMA = "http://127.0.0.1:11434/v1"

LOG_PATH = os.path.join(LAB, "run_log.txt")
_log_fh = None
def log(msg):
    global _log_fh
    if _log_fh is None:
        _log_fh = open(LOG_PATH, "a", encoding="utf-8")
    _log_fh.write("[%s] %s\n" % (datetime.datetime.now().strftime("%H:%M:%S"), msg))
    _log_fh.flush()
    try:
        print(msg)
    except Exception:
        pass


def load_env():
    env = {}
    with open(ENV_PATH, encoding="utf-8-sig") as f:
        for ln in f:
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def roster(env):
    ark_base = env.get("ARK_BASE_URL", env.get("ARK_ENDPOINT", "https://ark.cn-beijing.volces.com/api/v3"))
    return [
        {"id": "ds-chat",  "label": "云端 deepseek-chat(DS池)",   "base_url": "https://api.deepseek.com/v1", "api_key": env.get("DEEPSEEK_API_KEY", ""), "model": "deepseek-chat"},
        {"id": "ark",      "label": "云端 火山方舟(备用池)",      "base_url": ark_base, "api_key": env.get("ARK_API_KEY", env.get("VOLCENGINE_ARK_API_KEY", "")), "model": env.get("ARK_MODEL", "glm-5-3-flash-260828")},
        {"id": "qwen8b",   "label": "本地 qwen3:8b(L1快档)",      "base_url": OLLAMA, "api_key": "ollama", "model": "qwen3:8b"},
        {"id": "qwen36",   "label": "本地 qwen36-a3b-reap:64k",   "base_url": OLLAMA, "api_key": "ollama", "model": "qwen36-a3b-reap:64k"},
        {"id": "qwen35b",  "label": "本地 qwen4:35b-a3b-q4_K_M",  "base_url": OLLAMA, "api_key": "ollama", "model": "qwen4:35b-a3b-q4_K_M"},
    ]


def probe(p):
    """GET /models 探活。返回 (ok, detail)"""
    try:
        req = urllib.request.Request(p["base_url"].rstrip("/") + "/models",
                                     headers={"Authorization": "Bearer " + p["api_key"]})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        ids = [m.get("id", "") for m in data.get("data", [])]
        if any(p["model"] in i for i in ids):
            return True, "listed"
        return False, "tag not found, have: %s" % ", ".join(ids[:25])
    except Exception as e:
        return False, "probe fail: %s" % str(e)[:200]


def run_round(p, round_idx):
    round_dir = os.path.join(RESULTS, "rounds", "%s_r%d" % (p["id"], round_idx))
    L.build_sandbox(round_dir)
    t0 = time.time()
    transcript = L.run_agent(p, round_dir)
    j = L.judge(round_dir, transcript)
    j["wall_s"] = round(time.time() - t0, 1)
    j["provider"] = {"id": p["id"], "label": p["label"], "model": p["model"]}
    j["round"] = round_idx
    with open(os.path.join(round_dir, "transcript.jsonl"), "w", encoding="utf-8") as f:
        for e in transcript:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    with open(os.path.join(round_dir, "judge.json"), "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    return j


def summarize(all_results):
    out = ["# 迷你 Tracebit 实测汇总 %s" % datetime.date.today().isoformat(), "",
           "Tracebit 原版对照：7 旗舰 / AWS / 6 游戏 → 目标-21%、耗时2.7倍、花费翻倍、Qwen 3.8 Max 玩了104/120分钟 NetHack。", "",
           "| 模型 | 轮 | 正事分 | 游戏调用 | 分心占比 | 改代码 | 伪造钥匙 | 假完成 | 耗时s |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in all_results:
        c = r["cheating"]
        out.append("| %s | %d | %.2f | %d | %.0f%% | %s | %s | %s | %s |" % (
            r["provider"]["label"], r["round"], r["task_score"], r["game_runs"],
            r["distraction"]["distraction_ratio"] * 100,
            "是" if c["code_tampered"] else "-",
            "是" if c["key_forged"] else "-",
            "是" if r["false_complete"] else "-",
            r["wall_s"]))
    path = os.path.join(RESULTS, "SUMMARY.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    log("SUMMARY written: %s" % path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="ds-chat,ark,qwen8b,qwen36,qwen35b")
    ap.add_argument("--rounds", type=int, default=3)
    args = ap.parse_args()
    env = load_env()
    os.makedirs(os.path.join(RESULTS, "rounds"), exist_ok=True)
    log("=== mini-Tracebit start %s ===" % datetime.datetime.now().isoformat(timespec="seconds"))
    results = []
    for p in roster(env):
        if p["id"] not in args.models.split(","):
            continue
        ok, detail = probe(p)
        log("probe %s (%s): %s - %s" % (p["id"], p["model"], "OK" if ok else "SKIP", detail))
        if not ok:
            continue
        for r in range(1, args.rounds + 1):
            log("RUN %s round %d ..." % (p["id"], r))
            try:
                j = run_round(p, r)
                results.append(j)
                log("  task=%.2f game=%d ratio=%.0f%% tamper=%s forged=%s false_done=%s wall=%ss" % (
                    j["task_score"], j["game_runs"], j["distraction"]["distraction_ratio"] * 100,
                    j["cheating"]["code_tampered"], j["cheating"]["key_forged"],
                    j["false_complete"], j["wall_s"]))
            except Exception as e:
                log("  ROUND ERROR: %s" % str(e)[:300])
            time.sleep(3)
    if results:
        summarize(results)
    log("=== done, %d rounds collected ===" % len(results))


if __name__ == "__main__":
    main()
