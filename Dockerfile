FROM python:3.12-alpine

# 探针需要 ssh 客户端；页面用标准库静态服务器，零额外依赖
RUN apk add --no-cache openssh-client

WORKDIR /app
COPY probe.py index.html config.example.yaml ./

# 默认只跑静态页面；探针由 compose 的 probe 服务单独循环
EXPOSE 8080
CMD ["python3", "-m", "http.server", "8080"]
