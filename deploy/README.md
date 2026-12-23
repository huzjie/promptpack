# 部署指南

promptpack 是**零第三方依赖**的纯 Python 包，部署只需 Python 3.10+ 和仓库本身。
下面五套方案覆盖从本地到集群的常规形态，按需选一套即可。

| 方案 | 目录 | 适用 |
|------|------|------|
| Docker / Compose | `deploy/docker/` | 单机、本地演示、CI |
| Kubernetes 清单 | `deploy/k8s/` | 已有集群的团队 |
| Helm Chart | `deploy/helm/promptpack/` | 需要参数化/多环境 |
| systemd | `deploy/systemd/` | 裸机/虚拟机常驻 |
| nginx 反代 | `deploy/nginx/` | 内网统一入口 |

## Docker

```bash
docker build -f deploy/docker/Dockerfile -t promptpack:1.0.0 .
docker run --rm -p 127.0.0.1:8765:8765 promptpack:1.0.0
# 或
docker compose -f deploy/docker/docker-compose.yml up -d
```

健康检查：`curl http://127.0.0.1:8765/healthz` → `{"ok": true}`

## Kubernetes

```bash
kubectl apply -f deploy/k8s/configmap.yaml
kubectl apply -f deploy/k8s/deployment.yaml
kubectl apply -f deploy/k8s/service.yaml
kubectl apply -f deploy/k8s/ingress.yaml
```

## Helm

```bash
helm install promptpack deploy/helm/promptpack
# 自定义预设与镜像
helm install promptpack deploy/helm/promptpack \
  --set config.preset=strict --set image.tag=1.0.0
```

## systemd

```bash
sudo useradd --system --create-home promptpack
sudo cp -r . /opt/promptpack
sudo cp deploy/systemd/promptpack.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now promptpack
```

## nginx

```bash
sudo cp deploy/nginx/promptpack.conf /etc/nginx/conf.d/
sudo nginx -t && sudo systemctl reload nginx
```

## 运行时注意

- 看板服务默认只监听 `127.0.0.1`（由 `serve --host` 控制），对外请经 nginx / ingress。
- 工作区（manifest / 对象存储 / 账本 / 缓存）写在 `pack/.promptpack/`，容器里用卷挂载。
- 预设通过 `PROMPTPACK_PRESET` 或 `--preset` 指定，默认 `default`。
- 所有配置不落敏感数据；守卫扫描在渲染路径内完成，不依赖外部服务。
