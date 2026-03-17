FROM python:3.11-slim

# System deps for OpenCV and PaddlePaddle
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download PaddleOCR models so first request doesn't need network.
# Can't run PaddlePaddle under QEMU (arm→amd64), so download with curl.
RUN mkdir -p /root/.paddleocr/whl/det/en/en_PP-OCRv3_det_infer \
    && mkdir -p /root/.paddleocr/whl/rec/en/en_PP-OCRv4_rec_infer \
    && mkdir -p /root/.paddleocr/whl/cls/ch_ppocr_mobile_v2.0_cls_infer \
    && curl -sL https://paddleocr.bj.bcebos.com/PP-OCRv3/english/en_PP-OCRv3_det_infer.tar \
       -o /root/.paddleocr/whl/det/en/en_PP-OCRv3_det_infer/en_PP-OCRv3_det_infer.tar \
    && cd /root/.paddleocr/whl/det/en/en_PP-OCRv3_det_infer && tar xf en_PP-OCRv3_det_infer.tar \
    && curl -sL https://paddleocr.bj.bcebos.com/PP-OCRv4/english/en_PP-OCRv4_rec_infer.tar \
       -o /root/.paddleocr/whl/rec/en/en_PP-OCRv4_rec_infer/en_PP-OCRv4_rec_infer.tar \
    && cd /root/.paddleocr/whl/rec/en/en_PP-OCRv4_rec_infer && tar xf en_PP-OCRv4_rec_infer.tar \
    && curl -sL https://paddleocr.bj.bcebos.com/dygraph_v2.0/ch/ch_ppocr_mobile_v2.0_cls_infer.tar \
       -o /root/.paddleocr/whl/cls/ch_ppocr_mobile_v2.0_cls_infer/ch_ppocr_mobile_v2.0_cls_infer.tar \
    && cd /root/.paddleocr/whl/cls/ch_ppocr_mobile_v2.0_cls_infer && tar xf ch_ppocr_mobile_v2.0_cls_infer.tar

COPY app/ ./app/

ENV TMPDIR=/tmp
ENV DEBUG_SAVE_FRAMES=false
ENV PROCESSING_MODE=balanced

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
