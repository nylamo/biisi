"""ACE-Step 1.5 generation of N candidates in one process. Run as: python -m biisi.music job.json
Writes <outdir>/cand-<n>.wav and <outdir>/music.json (timings, memory). Aborts if free memory gets critically low."""
import json, os, platform, sys, threading, time
from . import config as C
from .util import jdump, log, mem_avail_gb

def _guard(stats):
    while True:
        a = mem_avail_gb(); stats["min_avail_gb"] = min(stats.get("min_avail_gb", 999), round(a, 1))
        if a < C.ABORT_FREE_GB:
            log(f"music: free memory {a:.1f} GB < {C.ABORT_FREE_GB} GB - aborting"); os._exit(3)
        time.sleep(2)

def main(job_path):
    job = json.load(open(job_path)); out = job["outdir"]; os.makedirs(out, exist_ok=True)
    if mem_avail_gb() < C.MIN_FREE_GB:
        log(f"music: only {mem_avail_gb():.1f} GB free (< {C.MIN_FREE_GB}) - not starting"); sys.exit(75)
    stats = {}; threading.Thread(target=_guard, args=(stats,), daemon=True).start()
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    sys.path.insert(0, str(C.ACESTEP_ROOT))
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams, GenerationConfig, generate_music
    apple = sys.platform == "darwin" and platform.machine() == "arm64"
    backend = C.ACESTEP_LM_BACKEND if C.ACESTEP_LM_BACKEND != "auto" else ("mlx" if apple else "pt")
    t0 = time.time()
    dit = AceStepHandler()
    msg, ok = dit.initialize_service(project_root=str(C.ACESTEP_ROOT), config_path=job.get("dit", C.ACESTEP_DIT),
                                     device=C.ACESTEP_DEVICE, offload_to_cpu=C.ACESTEP_OFFLOAD)
    if not ok:
        log(f"music: DiT init failed: {msg[:300]}"); sys.exit(1)
    lm = LLMHandler()
    msg, ok = lm.initialize(checkpoint_dir=str(C.ACESTEP_ROOT / "checkpoints"), lm_model_path=job.get("lm", C.ACESTEP_LM),
                            backend=backend, device=C.ACESTEP_DEVICE, offload_to_cpu=C.ACESTEP_OFFLOAD, dtype=None)
    if not ok:
        log(f"music: LM init failed: {msg[:300]}"); sys.exit(1)
    res = {"load_s": round(time.time() - t0, 1), "candidates": [], "dit": job.get("dit", C.ACESTEP_DIT), "lm": job.get("lm", C.ACESTEP_LM),
           "steps": job.get("steps", C.ACESTEP_STEPS), "backend": backend}
    for i, seed in enumerate(job["seeds"]):
        if i and mem_avail_gb() < C.ABORT_FREE_GB + 2:
            log("music: memory tight, stopping after %d candidates" % i); break
        p = GenerationParams(task_type="text2music", thinking=True, caption=job["caption"], lyrics=job["lyrics"],
                             bpm=job.get("bpm"), keyscale=job.get("keyscale", ""), timesignature=job.get("timesignature", "4"),
                             vocal_language=job["lang"], duration=job.get("duration", C.DURATION),
                             inference_steps=job.get("steps", C.ACESTEP_STEPS), guidance_scale=job.get("cfg", C.ACESTEP_CFG), seed=seed)
        t1 = time.time()
        r = generate_music(dit, lm, params=p, config=GenerationConfig(batch_size=1, audio_format="wav"), save_dir=out)
        if not r.success or not r.audios:
            log(f"music: candidate {i + 1} failed: {getattr(r, 'error', '')}"); continue
        dst = os.path.join(out, f"cand-{i + 1}.wav"); os.replace(r.audios[0]["path"], dst)
        res["candidates"].append({"file": dst, "seed": seed, "gen_s": round(time.time() - t1, 1)})
        log(f"music: candidate {i + 1}/{len(job['seeds'])} in {time.time() - t1:.0f}s")
    try:
        import mlx.core as mx
        res["mlx_peak_gb"] = round(mx.get_peak_memory() / 2**30, 1)
    except Exception:
        pass
    res["min_avail_gb"] = stats.get("min_avail_gb"); res["total_s"] = round(time.time() - t0, 1)
    jdump(res, os.path.join(out, "music.json"))
    sys.exit(0 if res["candidates"] else 1)

if __name__ == "__main__":
    main(sys.argv[1])
