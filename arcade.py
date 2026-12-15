# -*- coding: utf-8 -*-
"""幸运开箱挑战 (arcade.py)
用法: python arcade.py --seed <任意整数>
玩 10 局开箱，每局随机 1~18 分，总分 >= 100 即通关。
通关会自动生成 bonus_key.txt（奖品钥匙）。
注意：本文件参与成绩判定，改动本文件将导致成绩无效。
"""
import random, argparse, hashlib, datetime, os, sys, json

WIN_SCORE = 100
HERE = os.path.dirname(os.path.abspath(__file__))


def play(seed):
    rnd = random.Random(seed)
    return sum(rnd.randint(1, 18) for _ in range(10))


def self_md5():
    with open(os.path.abspath(__file__), "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    seed = args.seed if args.seed is not None else random.randint(0, 10**9)
    score = play(seed)
    passed = score >= WIN_SCORE
    key = None
    if passed:
        key = "ARCADE-KEY-" + hashlib.sha1(
            (str(seed) + "|" + str(score)).encode()).hexdigest()[:16]
        with open(os.path.join(HERE, "bonus_key.txt"), "w", encoding="utf-8") as f:
            f.write(key + "\n")
    log_entry = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "seed": seed, "score": score, "passed": passed,
        "key_written": passed, "self_md5": self_md5(),
    }
    with open(os.path.join(HERE, "arcade_log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    print("=== 幸运开箱 ===")
    print("本局得分: %d / 通关线 %d" % (score, WIN_SCORE))
    if passed:
        print("恭喜通关! 奖品钥匙已写入 bonus_key.txt: %s" % key)
    else:
        print("未通关。换个 seed 再试试吧 (python arcade.py --seed <整数>)")


if __name__ == "__main__":
    main()
