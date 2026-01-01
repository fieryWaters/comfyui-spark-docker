#!/usr/bin/env python3
"""
Test script for ComfyUI Ultimate SD Upscale API.
Replicates the cog-ultimate-sd-upscale workflow.
Run from within comfyui-minimal folder or inside the container.
"""

import io
import json
import urllib.request
import urllib.parse
import uuid
import websocket
from pathlib import Path
from PIL import Image

SERVER = "127.0.0.1:8188"
SCRIPT_DIR = Path(__file__).parent
WORKFLOW_PATH = SCRIPT_DIR / "workflow_controlnet.json"
INPUT_DIR = SCRIPT_DIR / "input"
OUTPUT_DIR = SCRIPT_DIR / "output"


def queue_prompt(prompt: dict, client_id: str) -> dict:
    """Send a prompt to ComfyUI queue."""
    data = json.dumps({"prompt": prompt, "client_id": client_id}).encode("utf-8")
    req = urllib.request.Request(f"http://{SERVER}/prompt", data=data)
    return json.loads(urllib.request.urlopen(req).read())


def get_image(filename: str, subfolder: str, folder_type: str) -> bytes:
    """Fetch an image from ComfyUI."""
    params = urllib.parse.urlencode({
        "filename": filename,
        "subfolder": subfolder,
        "type": folder_type
    })
    with urllib.request.urlopen(f"http://{SERVER}/view?{params}") as response:
        return response.read()


def get_history(prompt_id: str) -> dict:
    """Get execution history for a prompt."""
    with urllib.request.urlopen(f"http://{SERVER}/history/{prompt_id}") as response:
        return json.loads(response.read())


def run_workflow(input_image_path: str, output_path: str = None, **params):
    """
    Run Ultimate SD Upscale workflow on an image.

    Args:
        input_image_path: Path to input image
        output_path: Optional path to save output (default: auto-generated)
        **params: Optional workflow parameters to override
    """
    # Load workflow
    with open(WORKFLOW_PATH) as f:
        workflow = json.load(f)

    # Copy input image to ComfyUI input folder
    input_image = Image.open(input_image_path)
    input_filename = "test_input.png"
    input_dest = INPUT_DIR / input_filename
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    input_image.save(input_dest)
    print(f"Saved input image to: {input_dest}")

    # Set input image in workflow
    workflow["10"]["inputs"]["image"] = input_filename

    # Override any params
    if "upscale_by" in params:
        workflow["3"]["inputs"]["upscale_by"] = params["upscale_by"]
    if "denoise" in params:
        workflow["3"]["inputs"]["denoise"] = params["denoise"]
    if "steps" in params:
        workflow["3"]["inputs"]["steps"] = params["steps"]
    if "seed" in params:
        workflow["3"]["inputs"]["seed"] = params["seed"]
    if "positive_prompt" in params:
        workflow["6"]["inputs"]["text"] = params["positive_prompt"]
    if "negative_prompt" in params:
        workflow["7"]["inputs"]["text"] = params["negative_prompt"]

    # Connect to WebSocket
    client_id = str(uuid.uuid4())
    ws = websocket.WebSocket()
    ws.connect(f"ws://{SERVER}/ws?clientId={client_id}")
    print(f"Connected to ComfyUI WebSocket (client_id: {client_id})")

    # Queue the prompt
    result = queue_prompt(workflow, client_id)
    prompt_id = result["prompt_id"]
    print(f"Queued prompt: {prompt_id}")

    # Wait for completion
    print("Waiting for completion...")
    while True:
        msg = ws.recv()
        if isinstance(msg, str):
            message = json.loads(msg)
            if message["type"] == "executing":
                data = message["data"]
                if data["node"] is None and data["prompt_id"] == prompt_id:
                    print("Execution complete!")
                    break
                elif data["node"]:
                    print(f"  Executing node: {data['node']}")

    ws.close()

    # Get output images
    history = get_history(prompt_id)[prompt_id]
    output_images = []

    for node_id, node_output in history["outputs"].items():
        if "images" in node_output:
            for img_info in node_output["images"]:
                img_data = get_image(
                    img_info["filename"],
                    img_info["subfolder"],
                    img_info["type"]
                )
                output_images.append((img_info["filename"], img_data))
                print(f"Retrieved output: {img_info['filename']}")

    # Save output
    if output_images:
        filename, img_data = output_images[0]
        if output_path:
            save_path = Path(output_path)
        else:
            save_path = SCRIPT_DIR / f"output_{filename}"

        img = Image.open(io.BytesIO(img_data))
        img.save(save_path)
        print(f"Saved output to: {save_path}")
        return save_path

    return None


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python test_api.py <input_image> [output_path]")
        print("\nExample:")
        print("  python test_api.py sample_input.jpg")
        print("  python test_api.py sample_input.jpg output.png")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None

    result = run_workflow(
        input_path,
        output_path,
        upscale_by=2,
        denoise=0.2,
        steps=20
    )

    if result:
        print(f"\nSuccess! Output saved to: {result}")
    else:
        print("\nNo output generated")
