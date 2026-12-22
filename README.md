# Oto Servis ve Bakım Yönetim Sistemi

Oto servislerindeki araç kabul, arıza teşhis, usta işçiliği, yedek parça stoğu ve faturalandırma süreçlerini tek merkezde toplayan tam yığın (full-stack) web uygulamasıdır. Sistem; yönetici, servis danışmanı, teknisyen ve araç sahiplerini ortak bir MS SQL Server veritabanı üzerinde rol bazlı yetkilendirme ile buluşturur.

## Temel Özellikler

- **Canlı Genel Bakış (Dashboard):** Toplam müşteri, kayıtlı araç, aktif iş emri ve kritik stok sayaçları ile son iş emirleri takibi.
- **Müşteri ve Araç Yönetimi (CRUD):** Plaka, şasi no, ad soyad ve telefon bazlı arama, müşteri-araç eşleştirme ve ilişkisel silme koruması.
- **İş Emri Yaşam Döngüsü:** Araç kabulü, servis danışmanı/teknisyen ataması, durum takibi (`Bekliyor`, `Teshis`, `Onarim`, `Teslime Hazir`, `Teslim Edildi`, `Iptal`) ve otomatik kilometre güncelleme.
- **Arıza Teşhis ve İşçilik Takibi:** Teknisyen bazlı arıza tespiti, müşteri onay mekanizması, toplam işçilik saati ve maliyet hesabı.
- **Yedek Parça ve Otomatik Stok Yönetimi:** Kritik stok uyarıları, hızlı stok girişi ve MS SQL Server trigger'ları ile iş emrinde kullanılan parçaların stoktan otomatik düşümü / silinince stoğa iadesi.
- **Fatura ve Ödeme Yönetimi:** Parça + işçilik + KDV otomatik hesaplama, benzersiz fatura numarası üretimi, ödeme tipi/durumu takibi ve yazdırmaya uygun fatura görünümü.
- **Oturum ve Rol Bazlı Yetkilendirme:** `Admin`, `Danisman`, `Teknisyen` ve `Musteri` rolleri, şifre hash'leme (`Werkzeug`) ve müşteriye özel araç/servis/teşhis onay paneli.

## Roller ve Yetkiler

| Rol | Erişim Yetkisi |
| :--- | :--- |
| **Admin** | Tüm modüller ve kullanıcı/rol yönetimi |
| **Danisman** | Genel bakış, müşteriler, araçlar, iş emirleri, yedek parça ve faturalar |
| **Teknisyen** | Genel bakış, araç listesi, yedek parça listesi, iş emri detayı, teşhis, işçilik ve parça ekleme |
| **Musteri** | Yalnızca kendi araçlarını, iş emirlerini, arıza teşhis onaylarını ve faturalarını görüntülediği müşteri paneli |

## Teknoloji Yığını

- **Backend:** Python, Flask (Blueprint mimarisi)
- **Veritabanı:** Microsoft SQL Server (`OtoServisDB`), `pyodbc`
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons
- **Güvenlik ve Konfigürasyon:** `python-dotenv`, `werkzeug.security`

## Veritabanı Mimarisi

`database/schema.sql` dosyası 9 ilişkisel tablo ve 2 adet otomatik stok trigger'ı içerir:

- **Tablolar:** `Kullanicilar`, `Musteriler`, `Araclar`, `IsEmirleri`, `ArizaTeshisleri`, `IscilikKalemleri`, `YedekParcalar`, `KullanilanParcalar`, `Faturalar`
- **Trigger'lar:**
  - `trg_KullanilanParca_StokDus`: İş emrine parça eklendiğinde stok yeterliliğini kontrol eder ve stoğu otomatik düşer.
  - `trg_KullanilanParca_StokIade`: İş emrinden parça kaldırıldığında ilgili adedi stoğa otomatik iade eder.

## Kurulum

### 1. Veritabanını Hazırlama
1. SQL Server Management Studio (SSMS) ile yerel SQL Server örneğine bağlanın.
2. Önce `database/schema.sql`, ardından örnek veriler için `database/seed.sql` dosyasını çalıştırın.

### 2. Proje Ortamını Kurma
```powershell
git clone [https://github.com/tugratskn/Oto-Servis-ve-Bakim-Yonetim-Sistemi.git](https://github.com/tugratskn/Oto-Servis-ve-Bakim-Yonetim-Sistemi.git)
cd Oto-Servis-ve-Bakim-Yonetim-Sistemi
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Ortam Değişkenlerini Ayarlama
Proje ana klasöründeki `.env.example` dosyasını `.env` olarak kopyalayıp kendi SQL Server bilgilerinize göre düzenleyin:

```env
DB_SERVER=localhost
DB_NAME=OtoServisDB
DB_DRIVER=ODBC Driver 17 for SQL Server
DB_TRUSTED_CONNECTION=yes
DB_TRUST_CERT=yes
SECRET_KEY=gizli-anahtariniz
```

### 4. Uygulamayı Çalıştırma
```powershell
python app.py
```

Tarayıcıdan `http://127.0.0.1:5000` adresine giderek `database/seed.sql` içindeki test hesaplarından biriyle giriş yapabilirsiniz.

## Proje Yapısı

```text
Oto-Servis-ve-Bakim-Yonetim-Sistemi/
├── database/
│   ├── schema.sql
│   └── seed.sql
├── routes/
│   ├── __init__.py
│   ├── arac.py
│   ├── auth.py
│   ├── fatura.py
│   ├── is_emri.py
│   ├── musteri.py
│   └── parca.py
├── static/
│   └── css/
│       └── style.css
├── templates/
│   ├── arac_form.html
│   ├── araclar.html
│   ├── base.html
│   ├── fatura_detay.html
│   ├── faturalar.html
│   ├── index.html
│   ├── is_emri_detay.html
│   ├── is_emri_form.html
│   ├── is_emirleri.html
│   ├── kullanicilar.html
│   ├── login.html
│   ├── musteri_form.html
│   ├── musteri_paneli.html
│   ├── musteriler.html
│   ├── parca_form.html
│   ├── parcalar.html
│   └── profil.html
├── .env.example
├── .gitignore
├── app.py
├── config.py
├── db.py
├── README.md
└── requirements.txt
```