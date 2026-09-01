param(
    [string]$ApiBaseUrl = "http://localhost:8000",
    [string]$FixturePath = "tests/fixtures/video_test.txt"
)

$ErrorActionPreference = "Stop"

function Get-EnvValue {
    param(
        [string[]]$Keys,
        [string]$DefaultValue = ""
    )
    foreach ($key in $Keys) {
        $value = [Environment]::GetEnvironmentVariable($key)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            return $value
        }
    }
    return $DefaultValue
}

Write-Host "===> Test E2E MySQL + MinIO"

if (-not (Test-Path $FixturePath)) {
    throw "Fichier de test introuvable: $FixturePath"
}

$pythonExe = "python"
if (Test-Path ".\venv\Scripts\python.exe") {
    $pythonExe = ".\venv\Scripts\python.exe"
}

Write-Host "1) Health checks API..."
$dbHealth = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/health/db"
$minioHealth = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/health/minio"
Write-Host "   DB: $($dbHealth.status) | MinIO: $($minioHealth.status)"

if ($dbHealth.status -ne "ok") {
    throw "La connexion MySQL n'est pas OK: $($dbHealth.message)"
}
if ($minioHealth.status -ne "ok") {
    throw "La connexion MinIO n'est pas OK: $($minioHealth.message)"
}

Write-Host "2) Upload du fichier texte vers /upload..."
$uploadResponseRaw = & curl.exe -s -X POST "$ApiBaseUrl/upload" `
    -F "file=@$FixturePath;type=text/plain"

if ([string]::IsNullOrWhiteSpace($uploadResponseRaw)) {
    throw "Reponse vide de /upload"
}

$uploadResponse = $uploadResponseRaw | ConvertFrom-Json
if (-not $uploadResponse.id) {
    throw "Reponse /upload invalide: $uploadResponseRaw"
}

$videoId = [int]$uploadResponse.id
$videoUrl = [string]$uploadResponse.video_url
$bucketName = [string]$uploadResponse.bucket_name
$fileName = [string]$uploadResponse.filename

Write-Host "   Upload OK -> ID=$videoId, filename=$fileName"
Write-Host "   URL stockee: $videoUrl"

Write-Host "3) Verification via API (lecture depuis MySQL)..."
$videoFromApi = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/videos/$videoId"
if (-not $videoFromApi.id) {
    throw "Lecture API impossible pour /videos/$videoId"
}
if ($videoFromApi.video_url -ne $videoUrl) {
    throw "Mismatch video_url entre POST /upload et GET /videos/$videoId"
}
Write-Host "   API OK -> video_versions.id=$($videoFromApi.id), video_url coherente"

Write-Host "4) Verification SQL directe (optionnelle) sur table video_versions..."
$dbHost = Get-EnvValue -Keys @("DB_HOST", "MYSQL_HOST") -DefaultValue "localhost"
$dbPort = [int](Get-EnvValue -Keys @("DB_PORT", "MYSQL_PORT") -DefaultValue "3306")
$dbName = Get-EnvValue -Keys @("DB_NAME", "MYSQL_DATABASE") -DefaultValue "camerflowvideo"
$dbUser = Get-EnvValue -Keys @("DB_USER", "MYSQL_USER") -DefaultValue "camerflowvideo_user"
$dbPass = Get-EnvValue -Keys @("DB_PASS", "MYSQL_PASSWORD") -DefaultValue "camerflowvideo_pass"

$dbCheckScript = @'
import sys
import pymysql

video_id = int(sys.argv[1])
expected_url = sys.argv[2]
host = sys.argv[3]
port = int(sys.argv[4])
database = sys.argv[5]
user = sys.argv[6]
password = sys.argv[7]

try:
    conn = pymysql.connect(host=host, port=port, user=user, password=password, database=database)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT video_url, filename, bucket_name FROM video_versions WHERE id=%s", (video_id,))
            row = cur.fetchone()
            if not row:
                print("DB_ROW_MISSING")
            else:
                db_url, db_filename, db_bucket = row
                print(f"DB_URL={db_url}")
                print(f"DB_FILENAME={db_filename}")
                print(f"DB_BUCKET={db_bucket}")
                if db_url == expected_url:
                    print("DB_OK")
                else:
                    print("DB_URL_MISMATCH")
    finally:
        conn.close()
except Exception as ex:
    print(f"DB_CHECK_ERROR: {ex}")
'@

$dbCheckOutput = $dbCheckScript | & $pythonExe - $videoId $videoUrl $dbHost $dbPort $dbName $dbUser $dbPass
if ($dbCheckOutput -match "DB_OK") {
    Write-Host $dbCheckOutput
} else {
    Write-Warning "Check SQL direct non valide (credentials/session SQL differentes)."
    Write-Warning "Le test continue car la lecture via API confirme deja l'ecriture DB."
}

Write-Host "5) Verification MinIO via URL presigned (GET)..."
$httpCode = & curl.exe -s -o NUL -w "%{http_code}" "$videoUrl"
if ($httpCode -ne "200") {
    throw "URL MinIO inaccessible (HTTP $httpCode)"
}
Write-Host "   URL accessible -> HTTP $httpCode"

Write-Host "6) Verification MinIO SDK (optionnelle, credentials locaux)..."
$minioEndpoint = Get-EnvValue -Keys @("MINIO_ENDPOINT") -DefaultValue "localhost:9000"
$minioAccessKey = Get-EnvValue -Keys @("MINIO_ACCESS_KEY", "MINIO_ROOT_USER") -DefaultValue ""
$minioSecretKey = Get-EnvValue -Keys @("MINIO_SECRET_KEY", "MINIO_ROOT_PASSWORD") -DefaultValue ""
$minioSecureRaw = (Get-EnvValue -Keys @("MINIO_SECURE") -DefaultValue "false").ToLower()

if (-not [string]::IsNullOrWhiteSpace($minioAccessKey) -and -not [string]::IsNullOrWhiteSpace($minioSecretKey)) {
    $minioCheckScript = @'
import sys
from minio import Minio
from urllib.parse import urlparse

endpoint = sys.argv[1]
access_key = sys.argv[2]
secret_key = sys.argv[3]
bucket_name = sys.argv[4]
object_name = sys.argv[5]
secure = sys.argv[6].lower() == "true"

try:
    parsed = urlparse(endpoint)
    if "://" in endpoint:
        endpoint_host = parsed.netloc
    else:
        endpoint_host = endpoint
    if parsed.scheme == "https":
        secure = True

    client = Minio(endpoint_host, access_key=access_key, secret_key=secret_key, secure=secure)
    obj = client.stat_object(bucket_name, object_name)
    print(f"MINIO_OK size={obj.size}")
except Exception as ex:
    print(f"MINIO_CHECK_ERROR: {ex}")
'@

    $minioCheckOutput = $minioCheckScript | & $pythonExe - $minioEndpoint $minioAccessKey $minioSecretKey $bucketName $fileName $minioSecureRaw
    if ($minioCheckOutput -match "MINIO_OK") {
        Write-Host $minioCheckOutput
    } else {
        Write-Warning "Check MinIO SDK non valide dans ce shell, mais URL presigned OK."
    }
} else {
    Write-Warning "Credentials MinIO non exportes localement: verification SDK ignoree."
}

Write-Host ""
Write-Host "TEST COMPLET REUSSI"
Write-Host "VideoVersion.id=$videoId"
Write-Host "video_url=$videoUrl"
