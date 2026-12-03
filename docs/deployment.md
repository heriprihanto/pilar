# Panduan Ubuntu Server, PostgreSQL dan Nginx

Ini runbook Phase 1, **bukan catatan deployment yang sudah dilakukan**. IAM/Google OIDC sudah diimplementasikan; login interaktif, workflow, hardening, kebijakan produksi dan UAT masih perlu diverifikasi. Contoh memakai Ubuntu 24.04 LTS, Python 3.12+, Node 22.13+ LTS, PostgreSQL 16+, Nginx dan systemd. Domain `pilar.example`, path dan secret perlu diganti sesuai lingkungan. Docker tidak diperlukan.

## Persiapan host/staging

```bash
sudo apt update
sudo apt install nginx postgresql postgresql-client python3-venv curl ca-certificates
sudo systemctl enable --now postgresql nginx
sudo adduser --system --group --home /srv/pilar pilar
sudo -u postgres createuser --pwprompt pilar
sudo -u postgres createdb --owner=pilar pilar
```

Instal uv dan Node LTS dari sumber resmi menurut kebijakan administrator; periksa `python3 --version`, `uv --version`, `node --version`, `npm --version`, `psql --version`. Salin checkout terverifikasi ke `/srv/pilar`. Kode dan build hanya boleh ditulis operator deployment, bukan proses web. Dependency dipasang akun deploy dan dapat dibaca user service `pilar`. Jangan membuka permission seluruh home/system untuk service.

## Environment dan build

Salin `.env.example` ke `/etc/pilar/pilar.env` (tidak masuk Git). Atur owner `root:pilar`, mode direktori `0750`, file `0640`. Isi minimal:

```dotenv
APP_ENV=production
API_PREFIX=/api/v1
DATABASE_URL=postgresql+psycopg://pilar:<PASSWORD_PERCENT_ENCODED>@127.0.0.1:5432/pilar
CORS_ORIGINS=[]
DB_CONNECT_TIMEOUT_SECONDS=3
DB_STATEMENT_TIMEOUT_MS=3000
LOG_LEVEL=INFO
```

Placeholder password harus diganti; jangan menaruh secret nyata di command history, repository, frontend atau log. Backend produksi memakai environment dari systemd; tidak membutuhkan `.env` di checkout. Isi GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI HTTPS yang terdaftar, FRONTEND_URL HTTPS dan SESSION_SIGNING_KEY acak minimal 32 karakter untuk autentikasi Phase 2.

Sebagai operator deploy, pada checkout:

```bash
cd /srv/pilar/backend
uv sync --frozen --no-dev --python 3.12
cd /srv/pilar/frontend
npm ci
VITE_API_BASE_URL=/api/v1 VITE_BASE_PATH=/ npm run build
```

Pastikan `/srv/pilar/frontend/dist` dapat dibaca Nginx (`www-data` di Ubuntu); gunakan group/ACL terbatas pada artefak statis. Source/backend virtualenv hanya perlu dibaca/di-execute user service. Proses tidak memerlukan write permission ke kode.

## Migration gate

Sebelum migration produksi: persetujuan perubahan, backup terenkripsi, uji restore dan rehearsal staging. Migrasi destruktif membutuhkan persetujuan eksplisit. Jalankan revision sekali sebelum restart worker, bukan pada startup setiap worker. Muat environment sebagai operator berwenang; contoh dengan shell root:

```bash
cd /srv/pilar/backend
set -a
. /etc/pilar/pilar.env
set +a
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
```

File contoh memakai syntax assignment yang kompatibel shell/systemd. Untuk karakter shell khusus, gunakan quoting sesuai format atau injeksi dari secret manager. Jangan source file environment dari sumber tak tepercaya. Head `9515b0298513` memuat IAM/wilayah/audit serta metadata/instrumen/provenance; baseline saja tidak cukup. Ready hanya menguji query sederhana; migration gate tetap wajib.

## Service systemd

Simpan di `/etc/systemd/system/pilar.service`:

```ini
[Unit]
Description=PILAR FastAPI
After=network.target postgresql.service
Wants=postgresql.service

[Service]
Type=simple
User=pilar
Group=pilar
WorkingDirectory=/srv/pilar/backend
EnvironmentFile=/etc/pilar/pilar.env
ExecStart=/srv/pilar/backend/.venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 2 --no-access-log --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
UMask=0077

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pilar
sudo systemctl status pilar
sudo journalctl -u pilar --since '10 minutes ago'
curl --fail http://127.0.0.1:8000/api/v1/health/live
curl --fail http://127.0.0.1:8000/api/v1/health/ready
```

Sesuaikan worker/pool dengan kapasitas/connection budget hasil load test. Jangan memakai `--reload` pada produksi.

## Nginx HTTPS dan SPA fallback

Sediakan DNS dan sertifikat TLS resmi terlebih dahulu. Contoh `/etc/nginx/sites-available/pilar` memakai path sertifikat placeholder; validasi sesudah path nyata tersedia. Tidak ada sertifikat/domain yang diterbitkan dalam Phase 1.

```nginx
server {
    listen 80;
    server_name pilar.example;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name pilar.example;
    ssl_certificate /etc/letsencrypt/live/pilar.example/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/pilar.example/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    root /srv/pilar/frontend/dist;
    index index.html;
    client_max_body_size 4m;
    # Jangan merekam query callback Google/token; log aplikasi memberi request ID.
    access_log off;
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'" always;

    location /api/ {
        # Tanpa trailing slash: pertahankan prefix /api/v1 ke upstream.
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
    location /assets/ {
        try_files $uri =404;
        expires 1y;
    }
    location = /index.html {
        expires -1;
    }
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/pilar /etc/nginx/sites-enabled/pilar
sudo nginx -t
sudo systemctl reload nginx
curl --fail https://pilar.example/api/v1/health/ready
curl --fail https://pilar.example/status
```

Pada browser staging, reload `/status` harus memuat SPA; `/api/v1/tidak-ada` harus JSON 404 dari backend. Frontend/API same-origin berarti CORS allowlist dapat kosong. Perubahan base/prefix memerlukan Vite rebuild, Vue Router dan location Nginx yang konsisten. Batas ukuran upload direview saat fase lampiran.

## Operasi, backup dan rollback

- Pantau live/ready, 5xx log JSON/request ID, disk, koneksi PostgreSQL dan systemd. Batasi akses log/journald/database; jangan menyimpan body/secret pada log.
- Backup PostgreSQL harian ke penyimpanan terenkripsi yang ditetapkan operator dengan kontrol akses terpisah. `pg_dump --format=custom` dapat menjadi input enkripsi; gunakan `PGPASSFILE` mode 0600 atau secret injection, bukan password CLI. Jangan commit dump produksi.
- Uji restore memakai `pg_restore --exit-on-error` ke database staging baru, verifikasi snapshot/event dan akses setelah fase bisnis tersedia. Jangan menimpa produksi tanpa persetujuan.
- RPO 24 jam/RTO 4 jam dan retensi masih usulan. Restore/load/UAT dijadwalkan Phase 7; runbook ini tidak membuktikan AC-24.
- Rollback aplikasi memakai artefak yang kompatibel dengan skema berjalan dan restart service. Jangan otomatis `alembic downgrade`; skema/data membutuhkan rencana, backup dan persetujuan. Baseline no-op hanya dibalik untuk smoke test pada DB test.

Perintah host/Nginx/systemd ini belum dijalankan pada produksi atau staging terkelola.
