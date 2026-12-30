"""从豆包客户端提取指定音色的语音音频（CDP 模式）。

前提：豆包以 --remote-debugging-port=<port> 运行且已登录（不传 --user-data-dir，
沿用默认数据目录以保留登录态）。

用法：
    python tools/doubao_voice_extract.py --port 19222 --names 甜美桃子 豆姐

输出：
    out/doubao_voices/voice_list.json   官方音色列表原始响应
    out/doubao_voices/<音色名>.mp3      匹配音色的试听/合成音频
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import sys
import time
import urllib.request
from typing import Any

import websockets

DEFAULT_PORT = 19222
DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "doubao_voices")
DEFAULT_NAMES = ["甜美桃子", "豆姐"]
MAIN_PAGE_HINTS = ("doubao-chat/chat", "doubao-launcher/chat", "www.doubao.com")
AUDIO_URL_KEY = re.compile(r"(audio|voice|mp3|wav|ogg|m4a|tos|cdn|url|uri|preview)", re.I)
AUDIO_MIME = ("audio/", "octet-stream")


def cdp_targets(port: int) -> list[dict[str, Any]]:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as resp:
        return json.load(resp)


def pick_page(targets: list[dict[str, Any]]) -> dict[str, Any]:
    for hint in MAIN_PAGE_HINTS:
        for item in targets:
            if item.get("type") == "page" and hint in item.get("url", ""):
                return item
    raise RuntimeError("找不到豆包聊天页目标；确认豆包已用 --remote-debugging-port 启动")


def guess_ext(raw: bytes) -> str:
    if raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return ".mp3"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        return ".wav"
    if raw[:4] == b"OggS":
        return ".ogg"
    if raw[:4] == b"fLaC":
        return ".flac"
    return ".bin"


def find_voice_nodes(obj: Any, names: list[str], path: str = "$") -> list[tuple[str, dict[str, Any]]]:
    """递归定位包含目标音色名、且子树内有音频 URL 的最内层对象。"""
    hits: list[tuple[str, dict[str, Any]]] = []
    if isinstance(obj, dict):
        text = " ".join(str(v) for v in obj.values() if isinstance(v, (str, int, float)))
        if any(name in text for name in names) and collect_urls(obj):
            hits.append((path, obj))
            return hits
        for k, v in obj.items():
            hits.extend(find_voice_nodes(v, names, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_voice_nodes(v, names, f"{path}[{i}]"))
    return hits


def collect_urls(obj: Any, depth: int = 0) -> list[str]:
    """从任意 JSON 节点中收集看起来是音频文件的 http(s) URL。"""
    if depth > 8:
        return []
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.startswith(("http://", "https://")):
                if re.search(r"\.(mp3|wav|ogg|m4a|opus|aac|flac)(\?|$)", v, re.I) or AUDIO_URL_KEY.search(k):
                    out.append(v)
            else:
                out.extend(collect_urls(v, depth + 1))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(collect_urls(v, depth + 1))
    return out


class CDPClient:
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws: Any = None
        self.seq = 0
        self.pending: dict[int, asyncio.Future[Any]] = {}
        self.events: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.reader_task: asyncio.Task[Any] | None = None

    async def __aenter__(self) -> "CDPClient":
        self.ws = await websockets.connect(self.ws_url, max_size=None)
        self.reader_task = asyncio.create_task(self._reader())
        return self

    async def __aexit__(self, *_: Any) -> None:
        if self.reader_task:
            self.reader_task.cancel()
        if self.ws:
            await self.ws.close()

    async def _reader(self) -> None:
        while True:
            msg = json.loads(await self.ws.recv())
            mid = msg.get("id")
            if mid in self.pending:
                self.pending.pop(mid).set_result(msg)
            elif "method" in msg:
                await self.events.put(msg)

    async def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.seq += 1
        mid = self.seq
        fut: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self.pending[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        return await fut

    async def eval(self, expression: str) -> Any:
        r = await self.call(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
        )
        if "error" in r:
            raise RuntimeError(str(r["error"]))
        res = r.get("result", {})
        if "exceptionDetails" in res:
            raise RuntimeError(str(res["exceptionDetails"]))
        return res.get("result", {}).get("value")


async def fetch_api(cdp: CDPClient, path: str, body: dict[str, Any]) -> Any:
    """在豆包聊天页上下文调用 Web API，使用绝对 URL 以命中 cookie 域。"""
    url = path if path.startswith("http") else "https://www.doubao.com" + path
    expr = (
        "(async()=>{"
        f"const r=await fetch({json.dumps(url)},{{method:'POST',credentials:'include',"
        f"headers:{{'Content-Type':'application/json'}},body:{json.dumps(json.dumps(body, ensure_ascii=False))}}});"
        "const t=await r.text();"
        "return JSON.stringify({status:r.status,text:t});"
        "})()"
    )
    raw = await cdp.eval(expr)
    data = json.loads(raw)
    if data["status"] != 200:
        raise RuntimeError(f"{path} HTTP {data['status']}: {data['text'][:300]}")
    try:
        parsed = json.loads(data["text"])
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{path} 非 JSON 响应: {data['text'][:200]}") from exc
    code = parsed.get("code")
    if code not in (None, 0, 200):
        raise RuntimeError(f"{path} code={code} msg={parsed.get('msg')}")
    return parsed


async def download_in_page(cdp: CDPClient, url: str) -> bytes:
    """通过页面 fetch 下载音频并 base64 回传，复用登录态/同源限制。"""
    expr = (
        "(async()=>{"
        f"const r=await fetch({json.dumps(url)});"
        "if(!r.ok)return JSON.stringify({err:r.status});"
        "const b=new Uint8Array(await r.arrayBuffer());"
        "let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode.apply(null,b.subarray(i,i+8192));"
        "return JSON.stringify({b64:btoa(s)});"
        "})()"
    )
    res = json.loads(await cdp.eval(expr))
    if "err" in res:
        raise RuntimeError(f"下载音频失败 HTTP {res['err']}: {url}")
    return base64.b64decode(res["b64"])


async def capture_network(cdp: CDPClient, out_dir: str, stop_evt: asyncio.Event) -> None:
    """被动抓 Network 音频响应，兜底拿到播放器实际请求的音频流。"""
    req_urls: dict[str, str] = {}
    count = 0
    while not stop_evt.is_set():
        try:
            msg = await asyncio.wait_for(cdp.events.get(), timeout=0.5)
        except asyncio.TimeoutError:
            continue
        method = msg.get("method")
        params = msg.get("params", {})
        rid = params.get("requestId")
        if method == "Network.requestWillBeSent" and rid:
            req_urls[rid] = params.get("request", {}).get("url", "")
        elif method == "Network.responseReceived" and rid:
            resp = params.get("response", {})
            mime = resp.get("mimeType") or ""
            url = resp.get("url") or req_urls.get(rid, "")
            if not (any(m in mime for m in AUDIO_MIME) or re.search(r"\.(mp3|wav|ogg|m4a|opus)", url, re.I)):
                continue
            try:
                body = await cdp.call("Network.getResponseBody", {"requestId": rid})
                b = body.get("result", {})
                raw = base64.b64decode(b["body"]) if b.get("base64Encoded") else b.get("body", "").encode("utf-8")
                if len(raw) < 1024:
                    continue
                count += 1
                path = os.path.join(out_dir, f"captured_{int(time.time()*1000)}_{count}{guess_ext(raw)}")
                with open(path, "wb") as fh:
                    fh.write(raw)
                print(f"[抓包] {path} ({len(raw)} B) <- {url[:120]}", flush=True)
            except Exception as exc:
                print(f"[抓包] 跳过 {rid}: {exc}", flush=True)


async def run(args: argparse.Namespace) -> int:
    os.makedirs(args.out, exist_ok=True)
    targets = cdp_targets(args.port)
    page = pick_page(targets)
    print(f"[CDP] {page['title']} {page['url']}", flush=True)

    async with CDPClient(page["webSocketDebuggerUrl"]) as cdp:
        await cdp.call("Network.enable")
        await cdp.call("Runtime.enable")
        stop_evt = asyncio.Event()
        sniffer = asyncio.create_task(capture_network(cdp, args.out, stop_evt))

        # 官方音色列表（含 PGC 预置音色：甜美桃子、豆姐等）
        catalog: Any = {}
        for api in (
            "/alice/user_voice/pgc_voice_list",
            "/alice/user_voice/list",
            "/alice/user_voice/tab",
            "/alice/bot/voice_type_list",
        ):
            try:
                body = {"bot_id": args.bot_id, "bot_language_code": args.lang} if "voice_type_list" in api else {}
                data = await fetch_api(cdp, api, body)
                catalog[api] = data
                print(f"[接口] {api} 返回 {len(json.dumps(data, ensure_ascii=False))} 字符", flush=True)
            except Exception as exc:
                print(f"[接口] {api} 失败: {exc}", flush=True)

        with open(os.path.join(args.out, "voice_list.json"), "w", encoding="utf-8") as fh:
            json.dump(catalog, fh, ensure_ascii=False, indent=2)

        nodes = find_voice_nodes(catalog, args.names)
        print(f"[匹配] 找到 {len(nodes)} 个包含 {args.names} 的节点", flush=True)
        if not nodes:
            all_names = sorted({
                item.get("name", "")
                for item in catalog.get("/alice/user_voice/pgc_voice_list", {}).get("data", {}).get("pgc_voice_list", [])
                if isinstance(item, dict) and item.get("name")
            })
            print("[候选] 官方音色名: " + " / ".join(all_names), flush=True)
        saved = 0
        for path, node in nodes:
            print(f"  {path}: {json.dumps(node, ensure_ascii=False)[:400]}", flush=True)
            for url in collect_urls(node):
                # 只下载音频文件，跳过 icon/头像等图片 URL
                if not re.search(r"\.(mp3|wav|ogg|m4a|opus|aac|flac)(\?|$)", url, re.I):
                    continue
                try:
                    raw = await download_in_page(cdp, url)
                    if len(raw) < 1024:
                        continue
                    tag = next((n for n in args.names if n in json.dumps(node, ensure_ascii=False)), "voice")
                    safe = re.sub(r'[\\/:*?"<>|]', "_", tag)
                    dest = os.path.join(args.out, f"{safe}_{saved + 1}{guess_ext(raw)}")
                    with open(dest, "wb") as fh:
                        fh.write(raw)
                    print(f"[保存] {dest} ({len(raw)} B)", flush=True)
                    saved += 1
                except Exception as exc:
                    print(f"[保存] 失败 {url[:120]}: {exc}", flush=True)

        # 音色调音接口：对命中的 voice_id 请求预览合成，由 Network 抓包落盘
        voice_ids: list[str] = []
        def scan_ids(obj: Any) -> None:
            if isinstance(obj, dict):
                s = json.dumps(obj, ensure_ascii=False)
                if any(n in s for n in args.names):
                    for key in ("voice_id", "bot_voice_id", "ugc_voice_id", "id"):
                        v = obj.get(key)
                        if isinstance(v, (str, int)) and str(v) not in voice_ids:
                            voice_ids.append(str(v))
                for v in obj.values():
                    scan_ids(v)
            elif isinstance(obj, list):
                for v in obj:
                    scan_ids(v)
        scan_ids(catalog)

        if voice_ids and args.preview:
            print(f"[预览] voice_id={voice_ids} 触发 conf_preview_create，监听音频流 {args.wait} 秒", flush=True)
            try:
                r = await fetch_api(cdp, "/alice/audio/conf_preview_create", {
                    "voice_list": voice_ids,
                    "bot_language": args.lang,
                    "pitch": 0,
                    "speech_rate": 0,
                })
                print(f"[预览] 返回: {json.dumps(r, ensure_ascii=False)[:600]}", flush=True)
            except Exception as exc:
                print(f"[预览] 失败: {exc}", flush=True)
            await asyncio.sleep(args.wait)

        stop_evt.set()
        await asyncio.wait_for(sniffer, timeout=2)
        print(f"[完成] 输出目录 {args.out}，直接下载 {saved} 个，抓包见 captured_* 文件", flush=True)
        return 0 if saved else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="提取豆包指定音色的语音音频")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"CDP 端口（默认 {DEFAULT_PORT}）")
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出目录")
    ap.add_argument("--names", nargs="+", default=DEFAULT_NAMES, help="音色名关键词（默认 甜美桃子 豆姐）")
    ap.add_argument("--bot-id", default="", help="voice_type_list 所需 bot_id")
    ap.add_argument("--lang", default="zh-CN", help="bot_language_code（默认 zh-CN）")
    ap.add_argument("--preview", action="store_true", help="命中 voice_id 后请求试听预览接口")
    ap.add_argument("--wait", type=float, default=8.0, help="等待网络音频抓包秒数")
    return asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
