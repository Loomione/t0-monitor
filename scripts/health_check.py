#!/usr/bin/env python3
"""t0-monitor 启动前自检：杀旧进程 + 字段校验"""
import os, sys, signal, yaml, time

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.yaml")

def kill_old_instances():
    """杀所有旧 main.py 进程（除自己）"""
    my_pid = os.getpid()
    killed = 0
    for line in os.popen("ps aux | grep 'python.*main.py' | grep -v grep"):
        parts = line.split()
        if len(parts) < 2:
            continue
        pid = int(parts[1])
        if pid != my_pid:
            try:
                os.kill(pid, signal.SIGKILL)
                killed += 1
            except:
                pass
    if killed:
        print(f"🧹 清理旧进程: {killed}个")
    return killed

def validate_fields():
    """验证 API 返回的关键字段是否合理"""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.quote_fetcher import QuoteFetcher
    
    with open(CONFIG_PATH) as f:
        cfg = yaml.safe_load(f)
    
    f = QuoteFetcher(cfg)
    quotes = f.fetch_all()
    
    if not quotes:
        print("❌ 无法获取行情，自检失败")
        return False
    
    all_ok = True
    for q in quotes:
        name = q["name"]
        price = q["price"]
        avg = q.get("avg_price", 0)
        vr = q.get("volume_ratio", 0)
        
        # 检查1: VWAP 在现价 ±20% 内
        if avg <= 0:
            print(f"❌ {name}: VWAP={avg} (为0或负)")
            all_ok = False
        elif abs(avg - price) / price > 0.20:
            print(f"❌ {name}: VWAP={avg} 偏离现价{price}超20%")
            all_ok = False
        
        # 检查2: 量比在合理范围
        if vr <= 0 or vr > 50:
            print(f"❌ {name}: 量比={vr} 异常")
            all_ok = False
        
        # 检查3: 外盘+内盘 > 0
        outer = q.get("outer_vol", 0)
        inner = q.get("inner_vol", 0)
        if outer + inner <= 0 and q.get("volume", 0) > 0:
            print(f"⚠️ {name}: 内外盘均为0但成交量>0")
    
    if all_ok:
        print(f"✅ 字段校验通过: {', '.join(q['name'] for q in quotes)}")
        for q in quotes:
            print(f"   {q['name']}: 现价{q['price']} VWAP={q['avg_price']} 量比={q['volume_ratio']}")
    
    return all_ok

if __name__ == "__main__":
    kill_old_instances()
    if validate_fields():
        sys.exit(0)
    else:
        print("\n⛔ 自检失败，拒绝启动。请检查 API 字段映射。")
        sys.exit(1)
