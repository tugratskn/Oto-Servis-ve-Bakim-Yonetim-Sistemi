from flask import Flask, flash, redirect, render_template, request, session, url_for
from config import Config
from db import fetch_all, fetch_one
from routes.arac import arac_bp
from routes.auth import ROL_ETIKET, auth_bp
from routes.fatura import fatura_bp
from routes.is_emri import is_emri_bp
from routes.musteri import musteri_bp
from routes.parca import parca_bp

app = Flask(__name__)
app.config.from_object(Config)

app.register_blueprint(auth_bp)
app.register_blueprint(musteri_bp)
app.register_blueprint(arac_bp)
app.register_blueprint(is_emri_bp)
app.register_blueprint(parca_bp)
app.register_blueprint(fatura_bp)

ACIK_ENDPOINTLER = {"auth.giris", "static"}
ORTAK_OTURUM_ENDPOINTLER = {"auth.cikis", "auth.profil"}
MUSTERI_ENDPOINTLER = {"auth.musteri_paneli", "auth.musteri_teshis_onayla"} | ORTAK_OTURUM_ENDPOINTLER
ADMIN_ONLY_ENDPOINTLER = {"auth.kullanicilar", "auth.kullanici_ekle", "auth.kullanici_durum"}
TEKNISYEN_ENDPOINTLER = {
    "index",
    "arac.liste",
    "parca.liste",
    "is_emri.liste",
    "is_emri.detay",
    "is_emri.guncelle",
    "is_emri.teshis_ekle",
    "is_emri.teshis_onay_degistir",
    "is_emri.teshis_sil",
    "is_emri.iscilik_ekle",
    "is_emri.iscilik_sil",
    "is_emri.parca_ekle",
    "is_emri.parca_sil",
} | ORTAK_OTURUM_ENDPOINTLER


@app.before_request
def yetki_kontrol():
    endpoint = request.endpoint
    if not endpoint or endpoint in ACIK_ENDPOINTLER:
        return None

    if not session.get("kullanici_id"):
        return redirect(url_for("auth.giris"))

    rol = session.get("rol")

    if rol == "Musteri":
        if endpoint == "index":
            return redirect(url_for("auth.musteri_paneli"))
        if endpoint not in MUSTERI_ENDPOINTLER:
            flash("Bu sayfaya erişim yetkiniz bulunmamaktadır.", "warning")
            return redirect(url_for("auth.musteri_paneli"))
        return None

    if endpoint in {"auth.musteri_paneli", "auth.musteri_teshis_onayla"}:
        return redirect(url_for("index"))

    if rol == "Admin":
        return None

    if rol == "Danisman":
        if endpoint in ADMIN_ONLY_ENDPOINTLER:
            flash("Kullanıcı yönetimi yalnızca yönetici yetkisine açıktır.", "warning")
            return redirect(url_for("index"))
        return None

    if rol == "Teknisyen":
        if endpoint not in TEKNISYEN_ENDPOINTLER:
            flash("Bu işlem için yetkiniz bulunmamaktadır.", "warning")
            return redirect(url_for("index"))
        return None

    session.clear()
    return redirect(url_for("auth.giris"))


@app.context_processor
def oturum_bilgileri():
    if session.get("kullanici_id"):
        rol = session.get("rol", "")
        return {
            "aktif_kullanici": {
                "id": session.get("kullanici_id"),
                "ad_soyad": session.get("ad_soyad"),
                "email": session.get("email"),
                "rol": rol,
                "rol_etiket": ROL_ETIKET.get(rol, rol),
            }
        }
    return {"aktif_kullanici": None}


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