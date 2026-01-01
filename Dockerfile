FROM nvcr.io/nvidia/pytorch:25.11-py3

WORKDIR /workspace

# Install git and uv
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install uv

# Clone ComfyUI
RUN git clone https://github.com/comfyanonymous/ComfyUI.git

# Install ComfyUI requirements
WORKDIR /workspace/ComfyUI
# Install requirements but skip torch packages (already in NGC image with CUDA)
RUN grep -vE '^(torch|torchvision|torchaudio)$' requirements.txt > requirements-notorch.txt \
    && uv pip install --system --break-system-packages -r requirements-notorch.txt

EXPOSE 8188

CMD ["python", "main.py", "--listen", "0.0.0.0"]
