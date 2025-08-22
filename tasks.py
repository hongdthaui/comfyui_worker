import os
import torch
import requests
import cv2
import time 
import utils
import numpy as np
from io import BytesIO
from PIL import Image
from pathlib import Path
from collections import defaultdict
from celery import Celery
from urllib.parse import urlparse
from subprocess import call
from handler import handler
celery_app = Celery(
    "image_worker",
    broker="redis://:Hongtu1245@dev.zeezoo.mobi:6379/0",
    backend="redis://:Hongtu1245@dev.zeezoo.mobi:6379/0"
)
main_server = 'https://dev.zeezoo.mobi:8081'
faceid_url = 'https://huggingface.co/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid_sd15.bin'
model_to_pipe = {}
model_usage_count = defaultdict(int)
controlnet = None
lineart = None
face_analysis = None
MODEL_CACHE = 'models'

TMP_DIR = Path("/var/www/html")
TMP_DIR.mkdir(parents=True, exist_ok=True)
MAX_PIPE = 9
swap_face = True
def get_or_load_pipe(model_name: str, model_id: str):
    global model_to_pipe, controlnet
    print(f"model_to_pipe: {list(model_to_pipe.keys())}")
    print(f"model_usage_count: {list(model_usage_count.keys())}")
    if model_name in model_to_pipe:
            model_usage_count[model_name] += 1
            return model_to_pipe[model_name]
    if not model_id:
        raise ValueError(f"Unknown style: {style}")

    if len(model_to_pipe) >= MAX_PIPE:
        least_used = min(model_to_pipe, key=lambda k: model_usage_count.get(k, 0))
        print(f'delete pipe {least_used}')
        del model_to_pipe[least_used]
        torch.cuda.empty_cache()

    if controlnet is None:
        controlnet = ControlNetModel.from_pretrained(
            "lllyasviel/control_v11p_sd15_lineart", cache_dir=MODEL_CACHE,
            torch_dtype=torch.float16, variant="fp16"
        ).to("cuda")

    pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
        model_id, controlnet=controlnet, cache_dir=MODEL_CACHE,
        torch_dtype=torch.float16, safety_checker=None
    ).to("cuda")

    model_to_pipe[model_name] = pipe
    model_usage_count[model_name] = model_usage_count.get(model_name, 0) + 1

    return pipe

@celery_app.task(name="tasks.generate_image")
def generate_image(
    task_id: str, 
    style: str, 
    prompt: str, 
    n_prompt: str, 
    gender: str, 
    model_name: str, 
    model_id: str, 
    model_url: str, 
    image_url: str = None, 
    lora_url: str=None, 
    lora_scale: str=None, 
    controlnet_scale: float=1.0, 
    face_swap: bool=False,
    workflow: str=None,
    request_time: int= 0):
    #time.sleep(10)
    print(f'generate {style} model_name {model_name} model_id {model_id} prompt {prompt} n_prompt {n_prompt}')
    delay_time = (time.time() - request_time)
    start_time = time.time()
    job = {
        "id": task_id,
        "input": {
            "prompt": prompt,
            "n_prompt": n_prompt,
            "image_url": image_url,
            "model_url": model_url,
            "lora_url": lora_url,
            "lora_scale": lora_scale,
            "workflow": workflow
        }
    }
    final_result = handler(job)
    images = final_result['images']
    end_time = time.time()
    process_time = end_time - start_time
    if len(images) > 0:
        image = images[0]
        image_base64 = image['data'] if 'data' in image else image['url']
        image_bytes = base64.b64decode(image_base64)
        image = io.BytesIO(image_bytes)
        image = Image.open(image)
        img_path = TMP_DIR / f"{task_id}.jpg"
        image.save(img_path)
        worker_host = os.getenv("WORKER_HOST")
        image_url = f"{worker_host}/{task_id}.jpg"  # đường dẫn ảnh public từ Nginx
        res = requests.post(
            f"{main_server}/upload-result/{task_id}",
            json={"image_url": image_url},
            timeout=10
            )
    
        os.remove(img_path)
    upload_time = time.time() - end_time
    total_time = time.time() - request_time
    print(f"[{task_id}] Process OK. total: {total_time:.2f}s, delay: {delay_time:.2f}s, process: {process_time:.2f}s, upload: {upload_time:.2f}s")
    if total_time > 50:
        try:
            public_ip = requests.get("https://api64.ipify.org", timeout=5).text
        except Exception as e:
            public_ip = "Unknown"
        utils.send_telegram_bot(public_ip, "cartoon", f"[{task_id}] Total process {total_time:.2f}s, delay: {delay_time:.2f}s, process: {process_time:.2f}s, upload: {upload_time:.2f}s", False)
    return "done"
