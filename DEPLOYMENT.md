# Panduan Deploy Plant Disease AI

## Rekomendasi

Untuk kondisi project saat ini, pilihan terbaik adalah:

- `web` dijalankan sebagai Next.js container.
- `ml-ai` tetap dijalankan sebagai FastAPI container.
- PostgreSQL memakai instalasi yang sudah berjalan langsung di VPS.
- MinIO dijalankan sebagai container lewat Docker Compose.
- Semua service berada di satu VPS dulu, dengan reverse proxy HTTPS di depan.

Catatan penting: FastAPI bukan pengganti VPS. FastAPI adalah framework/API server untuk `ml-ai`; VPS adalah tempat menjalankan container FastAPI tersebut. Jadi pilihan praktisnya adalah "FastAPI di VPS Docker Compose" untuk tahap awal.

Kenapa VPS Docker Compose lebih cocok untuk project ini:

- `ml-ai` membawa model TensorFlow/YOLO dan dependency Python yang berat.
- `web` hanya proxy/client, sedangkan data analisis dimiliki oleh `ml-ai`.
- PostgreSQL host VPS dan object storage MinIO perlu backup yang terkontrol.
- Deploy satu server lebih sederhana untuk debugging awal dibanding memecah web, API, DB, dan storage ke banyak platform.

## Arsitektur Production Awal

Alur request:

1. Browser membuka `https://app.example.com`.
2. Reverse proxy meneruskan ke container `web`.
3. Next.js route `/api/*` memanggil `ml-ai` lewat internal Docker network: `http://ml-ai:8000`.
4. FastAPI menyimpan metadata analisis ke PostgreSQL yang berjalan di host VPS.
5. FastAPI menyimpan gambar original dan annotated ke MinIO.
6. URL gambar yang dikirim ke browser memakai `ML_PUBLIC_URL`, misalnya `https://api.example.com/uploads/...`.

Domain yang disarankan:

- `app.example.com` untuk web.
- `api.example.com` untuk FastAPI dan `/uploads/...`.

Port internal default:

- Web: `127.0.0.1:4000`
- FastAPI: `127.0.0.1:8000`
- PostgreSQL host VPS: `5432`, diakses container lewat `host.docker.internal:5432`
- MinIO API: `127.0.0.1:9000`
- MinIO Console: `127.0.0.1:9001`

Jangan expose PostgreSQL dan MinIO langsung ke internet. PostgreSQL boleh menerima koneksi dari subnet Docker, tetapi firewall publik tetap harus menutup port `5432`.

## Persiapan VPS

Gunakan Ubuntu LTS atau distro Linux server yang familiar.

Spesifikasi awal yang masuk akal:

- Minimum: 4 vCPU, 8 GB RAM, 80 GB disk.
- Lebih nyaman untuk model ML: 4-8 vCPU, 16 GB RAM.
- Jika inference lambat, pisahkan `ml-ai` ke VPS yang lebih kuat atau GPU server nanti.

Install kebutuhan dasar:

```bash
sudo apt update
sudo apt install -y git curl ca-certificates
```

Install Docker Engine dan Docker Compose plugin. Untuk VPS Ubuntu/Debian, gunakan repository resmi Docker.

Pertama cek OS VPS:

```bash
cat /etc/os-release
```

Lalu jalankan blok berikut:

```bash
# Hapus package Docker lama jika ada. Abaikan error jika package belum terpasang.
for pkg in docker.io docker-doc docker-compose docker-compose-v2 podman-docker containerd runc; do
  sudo apt-get remove -y "$pkg" || true
done

# Tentukan repo Docker yang sesuai dengan OS.
. /etc/os-release
DOCKER_OS="$ID"
DOCKER_CODENAME="${VERSION_CODENAME:-${UBUNTU_CODENAME:-}}"

# Jika VPS memakai turunan Ubuntu/Debian, paksa salah satu nilai ini sesuai base OS.
# Contoh:
# DOCKER_OS=ubuntu
# DOCKER_CODENAME=jammy
# DOCKER_OS=debian
# DOCKER_CODENAME=bookworm

echo "Docker repo OS       : $DOCKER_OS"
echo "Docker repo codename : $DOCKER_CODENAME"

if [ -z "$DOCKER_OS" ] || [ -z "$DOCKER_CODENAME" ]; then
  echo "Tidak bisa mendeteksi OS/codename. Isi DOCKER_OS dan DOCKER_CODENAME manual."
  exit 1
fi

# Tambahkan GPG key dan repository resmi Docker.
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL "https://download.docker.com/linux/${DOCKER_OS}/gpg" -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/${DOCKER_OS}
Suites: ${DOCKER_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

# Refresh APT dan pastikan package Docker sudah terlihat.
sudo apt-get update
apt-cache policy docker-ce

# Install Docker Engine + Compose plugin.
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Aktifkan service Docker:

```bash
sudo systemctl enable docker
sudo systemctl start docker
```

Verifikasi:

```bash
sudo docker run hello-world
docker compose version
```

Opsional, agar user deploy bisa menjalankan Docker tanpa `sudo`:

```bash
sudo usermod -aG docker $USER
newgrp docker
docker run hello-world
```

Jika `apt-cache policy docker-ce` masih menampilkan `Candidate: (none)`, repository Docker belum cocok dengan OS/codename VPS. Cek lagi output `cat /etc/os-release`, lalu set manual:

```bash
# Ubuntu 22.04
DOCKER_OS=ubuntu
DOCKER_CODENAME=jammy

# Ubuntu 24.04
DOCKER_OS=ubuntu
DOCKER_CODENAME=noble

# Debian 12
DOCKER_OS=debian
DOCKER_CODENAME=bookworm
```

Setelah itu ulangi bagian tambah GPG key/repository sampai install Docker. Jika memakai CentOS/Rocky/Alma/RHEL, gunakan instruksi repository `dnf/yum` dari dokumentasi Docker untuk distro tersebut.

Clone project:

```bash
git clone <repo-url> plant-disease-ai
cd plant-disease-ai
```

## Konfigurasi PostgreSQL Host VPS

Karena PostgreSQL sudah di-install langsung di VPS, Compose tidak menjalankan container PostgreSQL. Ini menghindari crash/bentrok port `5432`.

Buat database dan user aplikasi. Ganti password dengan nilai kuat:

```bash
sudo -u postgres psql
```

Di prompt `psql`:

```sql
CREATE USER plantdisease WITH PASSWORD 'change-this-postgres-password';
CREATE DATABASE plantdisease OWNER plantdisease;
\q
```

Test koneksi dari host:

```bash
psql "postgresql://plantdisease:change-this-postgres-password@127.0.0.1:5432/plantdisease" -c "select 1;"
```

Container `ml-ai` akan mengakses PostgreSQL host melalui `host.docker.internal:5432`. Agar ini berhasil, PostgreSQL host perlu listen pada interface yang bisa diakses Docker bridge dan `pg_hba.conf` perlu mengizinkan subnet Docker.

Cari lokasi config PostgreSQL:

```bash
sudo -u postgres psql -c "SHOW config_file;"
sudo -u postgres psql -c "SHOW hba_file;"
```

Di `postgresql.conf`, set:

```conf
listen_addresses = '*'
```

Di `pg_hba.conf`, tambahkan rule untuk subnet Docker private:

```conf
host    plantdisease    plantdisease    172.16.0.0/12    scram-sha-256
```

Reload PostgreSQL:

```bash
sudo systemctl restart postgresql
```

Pastikan firewall VPS tidak membuka `5432` ke publik. Jika memakai UFW:

```bash
sudo ufw deny 5432/tcp
```

## Konfigurasi Environment

Buat file `.env` dari template:

```bash
cp .env.example .env
nano .env
```

Minimal ubah nilai berikut:

```env
MINIO_ROOT_USER=<user-kuat>
MINIO_ROOT_PASSWORD=<password-kuat>

DATABASE_URL=postgresql+psycopg://plantdisease:<password-kuat>@host.docker.internal:5432/plantdisease

S3_ACCESS_KEY_ID=<user-kuat>
S3_SECRET_ACCESS_KEY=<password-kuat>
S3_BUCKET=plant-disease-uploads

ML_PUBLIC_URL=https://api.example.com

SUMOPOD_API_KEY=<api-key>
OPENAI_API_KEY=<opsional>
```

Pastikan credential MinIO di `S3_ACCESS_KEY_ID` dan `S3_SECRET_ACCESS_KEY` sama dengan `MINIO_ROOT_USER` dan `MINIO_ROOT_PASSWORD` untuk setup awal.

## Build dan Start Service

Jalankan:

```bash
docker compose up -d --build
```

Cek status:

```bash
docker compose ps
docker compose logs -f ml-ai
docker compose logs -f web
```

Verifikasi koneksi PostgreSQL dari dalam container `ml-ai`:

```bash
docker compose exec ml-ai python -c "from sqlalchemy import text; from db import get_engine; print(get_engine().connect().execute(text('select 1')).scalar())"
```

Jika command ini mencetak `1`, koneksi container ke PostgreSQL host sudah benar.

Container `ml-ai` akan menjalankan:

```bash
alembic -c alembic.ini upgrade head
uvicorn app:app --host 0.0.0.0 --port 8000
```

Artinya schema PostgreSQL dibuat otomatis saat container API start.

## Migrasi Data Lama

Sebelum migrasi, pastikan data lama tersedia di VPS:

- SQLite lama ada di `ml-ai/data/analyses.db`
- Gambar lama ada di `ml-ai/uploads`

Folder tersebut di-mount read-only ke container `ml-ai` khusus agar migration script bisa membaca data lama, lalu mengirim hasilnya ke PostgreSQL host dan MinIO.

Setelah service hidup, migrasikan data dari SQLite lama:

```bash
docker compose exec ml-ai python migrate_sqlite_to_postgres.py --dry-run
docker compose exec ml-ai python migrate_sqlite_to_postgres.py
```

Ekspektasi dari data saat ini:

- Source rows: `95`
- Status: `pending=86`, `verified=8`, `rejected=1`
- Missing images: `0`

Jika file lama tidak ada di VPS, copy dulu `ml-ai/data/analyses.db` dan `ml-ai/uploads` dari mesin lama/development ke path yang sama di VPS, lalu jalankan ulang command migrasi.

## Reverse Proxy HTTPS

Gunakan Caddy atau Nginx di host. Caddy lebih sederhana karena otomatis mengurus HTTPS.

Contoh Caddyfile:

```caddyfile
app.example.com {
  reverse_proxy 127.0.0.1:4000
}

api.example.com {
  reverse_proxy 127.0.0.1:8000
}
```

Reload Caddy setelah konfigurasi.

Pastikan DNS:

- `app.example.com` mengarah ke IP VPS.
- `api.example.com` mengarah ke IP VPS.

Firewall yang dibuka ke internet cukup:

- `22` untuk SSH
- `80` untuk HTTP
- `443` untuk HTTPS

Jangan buka port `5432`, `9000`, `9001`, `8000`, atau `4000` ke publik jika sudah memakai reverse proxy.

## Verifikasi Setelah Deploy

Cek API:

```bash
curl https://api.example.com/
curl https://api.example.com/analyses
```

Cek web:

```bash
curl -I https://app.example.com
```

Test manual:

1. Buka `https://app.example.com`.
2. Upload gambar dari halaman supervisor.
3. Pastikan hasil tersimpan.
4. Buka manager/agronomist dashboard.
5. Pastikan gambar original dan annotated bisa tampil.
6. Update note/review.
7. Cek log jika ada error:

```bash
docker compose logs -f ml-ai
docker compose logs -f web
```

## Backup

Backup PostgreSQL:

```bash
mkdir -p backups
PGPASSWORD=<password-kuat> pg_dump -h 127.0.0.1 -U plantdisease plantdisease > backups/plantdisease-$(date +%F).sql
```

Backup MinIO:

- Backup Docker volume `minio_data`, atau
- Gunakan tool S3-compatible seperti `mc mirror` ke disk/server lain.

Backup harus mencakup PostgreSQL dan MinIO dalam periode yang sama, karena row database menyimpan referensi object gambar.

## Update Aplikasi

```bash
git pull
docker compose up -d --build
docker compose logs -f ml-ai
docker compose logs -f web
```

Jika ada migration baru, container `ml-ai` menjalankan Alembic saat start.

## Kapan Perlu Dipisah dari Satu VPS?

Tetap di satu VPS dulu jika:

- Traffic masih kecil sampai menengah.
- Tim ingin setup sederhana dan mudah dipantau.
- Biaya perlu efisien.
- Belum butuh autoscaling.

Mulai pisahkan jika:

- Inference ML mulai lambat atau menghabiskan RAM/CPU.
- Upload gambar makin banyak dan backup volume membesar.
- Web perlu CDN/global edge.
- Database butuh high availability.

Tahap scale berikutnya:

- Web pindah ke Vercel atau managed Next.js.
- PostgreSQL pindah ke managed PostgreSQL.
- MinIO pindah ke Cloudflare R2/AWS S3.
- `ml-ai` tetap container FastAPI, tapi dijalankan di VPS/VM khusus ML atau managed container.

## Referensi Resmi

- FastAPI Docker deployment: https://fastapi.tiangolo.com/deployment/docker/
- FastAPI deployment concepts: https://fastapi.tiangolo.com/deployment/concepts/
- Docker Compose docs: https://docs.docker.com/compose/
- Next.js self-hosting: https://nextjs.org/docs/app/guides/self-hosting
- MinIO Docker Compose docs: https://github.com/minio/minio/blob/master/docs/orchestration/docker-compose/README.md
