# ==================================================================
#  Raj Dev  |  Telegram: @raj_dev_01  |  GitHub: rajdev9101
#  Updates: t.me/raj_update_channel  |  Support: t.me/raj_support_group
# ==================================================================

FROM python:3.12.2

RUN apt-get update && \
    apt-get install -y --no-install-recommends git && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /Raj-dev

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip --root-user-action=ignore && \
    pip install --no-cache-dir -r requirements.txt --root-user-action=ignore

COPY . .

CMD ["python3", "bot.py"]
