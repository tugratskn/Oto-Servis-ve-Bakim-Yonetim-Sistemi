from flask import Flask, render_template
from config import Config
from db import fetch_all, fetch_one
from routes.arac import arac_bp
from routes.fatura import fatura_bp
from routes.is_emri import is_emri_bp
from routes.musteri import musteri_bp
from routes.parca import parca_bp

app = Flask(__name__)
app.config.from_object(Config)

app.register_blueprint(musteri_bp)
app.register_blueprint(arac_bp)
app.register_blueprint(is_emri_bp)
app.register_blueprint(parca_bp)
app.register_blueprint(fatura_bp)


@app.route("/")
def index():
    ozet = {
        "musteri_sayisi": fetch_one("SELECT COUNT(*) AS Sayi FROM Musteriler")["Sayi"],
        "arac_sayisi": fetch_one("SELECT COUNT(*) AS Sayi FROM Araclar")["Sayi"],
        "aktif_is_emri": fetch_one(
            "SELECT COUNT(*) AS Sayi FROM IsEmirleri WHERE Durum NOT IN ('Teslim Edildi', 'Iptal')"
        )["Sayi"],
        "kritik_stok": fetch_one(
            "SELECT COUNT(*) AS Sayi FROM YedekParcalar WHERE StokAdedi <= KritikStokSeviyesi"
        )["Sayi"],
    }

    son_is_emirleri = fetch_all(
        """
        SELECT TOP 10
            ie.IsEmriID,
            a.Plaka,
            a.Marka,
            a.Model,
            m.AdSoyad AS MusteriAdi,
            ISNULL(k.AdSoyad, 'Atanmadi') AS TeknisyenAdi,
            ie.MusteriSikayeti,
            ie.Durum,
            ie.GirisTarihi
        FROM IsEmirleri ie
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        LEFT JOIN Kullanicilar k ON ie.AtananTeknisyenID = k.KullaniciID
        ORDER BY ie.GirisTarihi DESC
        """
    )

    kritik_parcalar = fetch_all(
        """
        SELECT ParcaKodu, ParcaAdi, StokAdedi, KritikStokSeviyesi, BirimFiyat
        FROM YedekParcalar
        WHERE StokAdedi <= KritikStokSeviyesi
        ORDER BY StokAdedi ASC
        """
    )

    return render_template(
        "index.html",
        ozet=ozet,
        son_is_emirleri=son_is_emirleri,
        kritik_parcalar=kritik_parcalar,
    )


if __name__ == "__main__":
    app.run(debug=True)