import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from db import execute_query, fetch_all, fetch_one

auth_bp = Blueprint("auth", __name__)

ROLLER = [
    ("Admin", "Yönetici"),
    ("Danisman", "Servis Danışmanı"),
    ("Teknisyen", "Teknisyen"),
    ("Musteri", "Müşteri"),
]
GECERLI_ROLLER = {r[0] for r in ROLLER}
ROL_ETIKET = {r[0]: r[1] for r in ROLLER}


def _sifre_dogrula(kayitli_sifre, girilen_sifre):
    if not kayitli_sifre:
        return False
    if kayitli_sifre.startswith(("scrypt:", "pbkdf2:")):
        return check_password_hash(kayitli_sifre, girilen_sifre)
    return kayitli_sifre == girilen_sifre


@auth_bp.route("/giris", methods=["GET", "POST"])
def giris():
    if session.get("kullanici_id"):
        if session.get("rol") == "Musteri":
            return redirect(url_for("auth.musteri_paneli"))
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        sifre = request.form.get("sifre", "")

        if not email or not sifre:
            flash("E-posta ve şifre alanları zorunludur.", "danger")
            return render_template("login.html", email=email)

        kullanici = fetch_one(
            """
            SELECT KullaniciID, AdSoyad, Email, SifreHash, Rol, AktifMi
            FROM Kullanicilar
            WHERE LOWER(Email) = ?
            """,
            (email,),
        )

        if not kullanici or not _sifre_dogrula(kullanici["SifreHash"], sifre):
            flash("E-posta veya şifre hatalı.", "danger")
            return render_template("login.html", email=email)

        if not kullanici["AktifMi"]:
            flash("Hesabınız pasif durumdadır. Lütfen yönetici ile iletişime geçin.", "warning")
            return render_template("login.html", email=email)

        if not kullanici["SifreHash"].startswith(("scrypt:", "pbkdf2:")):
            execute_query(
                "UPDATE Kullanicilar SET SifreHash = ? WHERE KullaniciID = ?",
                (generate_password_hash(sifre), kullanici["KullaniciID"]),
            )

        session.clear()
        session["kullanici_id"] = kullanici["KullaniciID"]
        session["ad_soyad"] = kullanici["AdSoyad"]
        session["email"] = kullanici["Email"]
        session["rol"] = kullanici["Rol"]

        flash(f"Hoş geldiniz, {kullanici['AdSoyad']}.", "success")
        if kullanici["Rol"] == "Musteri":
            return redirect(url_for("auth.musteri_paneli"))
        return redirect(url_for("index"))

    return render_template("login.html", email="")


@auth_bp.route("/cikis", methods=["POST"])
def cikis():
    session.clear()
    flash("Oturumunuz güvenli şekilde kapatıldı.", "info")
    return redirect(url_for("auth.giris"))


@auth_bp.route("/hesabim", methods=["GET", "POST"])
def profil():
    kullanici_id = session.get("kullanici_id")
    kullanici = fetch_one(
        """
        SELECT KullaniciID, AdSoyad, Email, Telefon, Rol, OlusturmaTarihi, SifreHash
        FROM Kullanicilar
        WHERE KullaniciID = ?
        """,
        (kullanici_id,),
    )
    if not kullanici:
        session.clear()
        return redirect(url_for("auth.giris"))

    if request.method == "POST":
        mevcut_sifre = request.form.get("mevcut_sifre", "")
        yeni_sifre = request.form.get("yeni_sifre", "")
        yeni_sifre_tekrar = request.form.get("yeni_sifre_tekrar", "")

        if not (mevcut_sifre and yeni_sifre and yeni_sifre_tekrar):
            flash("Tüm şifre alanlarını doldurunuz.", "danger")
        elif not _sifre_dogrula(kullanici["SifreHash"], mevcut_sifre):
            flash("Mevcut şifreniz hatalı.", "danger")
        elif len(yeni_sifre) < 6:
            flash("Yeni şifre en az 6 karakter olmalıdır.", "danger")
        elif yeni_sifre != yeni_sifre_tekrar:
            flash("Yeni şifreler birbiriyle uyuşmuyor.", "danger")
        else:
            execute_query(
                "UPDATE Kullanicilar SET SifreHash = ? WHERE KullaniciID = ?",
                (generate_password_hash(yeni_sifre), kullanici_id),
            )
            flash("Şifreniz başarıyla güncellendi.", "success")
            return redirect(url_for("auth.profil"))

    return render_template("profil.html", kullanici=kullanici, rol_etiket=ROL_ETIKET)


@auth_bp.route("/kullanicilar")
def kullanicilar():
    liste = fetch_all(
        """
        SELECT KullaniciID, AdSoyad, Email, Telefon, Rol, AktifMi, OlusturmaTarihi
        FROM Kullanicilar
        ORDER BY KullaniciID ASC
        """
    )
    return render_template(
        "kullanicilar.html",
        kullanicilar=liste,
        roller=ROLLER,
        rol_etiket=ROL_ETIKET,
    )


@auth_bp.route("/kullanicilar/yeni", methods=["POST"])
def kullanici_ekle():
    ad_soyad = request.form.get("ad_soyad", "").strip()
    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("sifre", "")
    telefon = request.form.get("telefon", "").strip() or None
    rol = request.form.get("rol", "").strip()

    if not (ad_soyad and email and sifre and rol in GECERLI_ROLLER):
        flash("Ad Soyad, E-posta, Şifre ve geçerli bir Rol seçimi zorunludur.", "danger")
        return redirect(url_for("auth.kullanicilar"))

    if len(sifre) < 6:
        flash("Şifre en az 6 karakter olmalıdır.", "danger")
        return redirect(url_for("auth.kullanicilar"))

    if rol == "Musteri" and not telefon:
        flash("Müşteri hesabı oluştururken telefon numarası zorunludur.", "danger")
        return redirect(url_for("auth.kullanicilar"))

    try:
        execute_query(
            """
            INSERT INTO Kullanicilar (AdSoyad, Email, SifreHash, Telefon, Rol, AktifMi)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (ad_soyad, email, generate_password_hash(sifre), telefon, rol),
        )

        if rol == "Musteri":
            yeni_kullanici = fetch_one(
                "SELECT KullaniciID FROM Kullanicilar WHERE LOWER(Email) = ?",
                (email,),
            )
            if yeni_kullanici:
                mevcut_musteri = fetch_one(
                    "SELECT MusteriID FROM Musteriler WHERE LOWER(ISNULL(Email, '')) = ? AND KullaniciID IS NULL",
                    (email,),
                )
                if mevcut_musteri:
                    execute_query(
                        "UPDATE Musteriler SET KullaniciID = ? WHERE MusteriID = ?",
                        (yeni_kullanici["KullaniciID"], mevcut_musteri["MusteriID"]),
                    )
                else:
                    execute_query(
                        """
                        INSERT INTO Musteriler (KullaniciID, AdSoyad, Telefon, Email)
                        VALUES (?, ?, ?, ?)
                        """,
                        (yeni_kullanici["KullaniciID"], ad_soyad, telefon, email),
                    )

        flash(f"'{ad_soyad}' kullanıcısı oluşturuldu.", "success")
    except pyodbc.IntegrityError:
        flash("Bu e-posta adresi sistemde zaten kayıtlı.", "danger")

    return redirect(url_for("auth.kullanicilar"))


@auth_bp.route("/kullanicilar/<int:kullanici_id>/durum", methods=["POST"])
def kullanici_durum(kullanici_id):
    if kullanici_id == session.get("kullanici_id"):
        flash("Kendi oturum açtığınız hesabı pasif hale getiremezsiniz.", "warning")
        return redirect(url_for("auth.kullanicilar"))

    execute_query(
        """
        UPDATE Kullanicilar
        SET AktifMi = CASE WHEN AktifMi = 1 THEN 0 ELSE 1 END
        WHERE KullaniciID = ?
        """,
        (kullanici_id,),
    )
    flash("Kullanıcı hesap durumu güncellendi.", "success")
    return redirect(url_for("auth.kullanicilar"))


@auth_bp.route("/musteri-paneli")
def musteri_paneli():
    kullanici_id = session.get("kullanici_id")
    musteri = fetch_one(
        """
        SELECT MusteriID, AdSoyad, Telefon, Email, Adres
        FROM Musteriler
        WHERE KullaniciID = ?
        """,
        (kullanici_id,),
    )

    if not musteri:
        return render_template(
            "musteri_paneli.html",
            musteri=None,
            araclar=[],
            is_emirleri=[],
            teshisler=[],
            faturalar=[],
        )

    musteri_id = musteri["MusteriID"]

    araclar = fetch_all(
        """
        SELECT AracID, Plaka, Marka, Model, ModelYili, Kilometre, YakitTipi
        FROM Araclar
        WHERE MusteriID = ?
        ORDER BY Plaka ASC
        """,
        (musteri_id,),
    )

    is_emirleri = fetch_all(
        """
        SELECT
            ie.IsEmriID,
            ie.GirisTarihi,
            ie.TahminiTeslimTarihi,
            ie.CikisTarihi,
            ie.MusteriSikayeti,
            ie.Durum,
            a.Plaka,
            a.Marka,
            a.Model,
            ISNULL(t.AdSoyad, 'Atanmadı') AS TeknisyenAdi
        FROM IsEmirleri ie
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        LEFT JOIN Kullanicilar t ON ie.AtananTeknisyenID = t.KullaniciID
        WHERE a.MusteriID = ?
        ORDER BY ie.IsEmriID DESC
        """,
        (musteri_id,),
    )

    teshisler = fetch_all(
        """
        SELECT
            ts.TeshisID,
            ts.IsEmriID,
            ts.TeshisAciklamasi,
            ts.TahminiMaliyet,
            ts.MusteriOnayi,
            ts.TeshisTarihi,
            a.Plaka
        FROM ArizaTeshisleri ts
        INNER JOIN IsEmirleri ie ON ts.IsEmriID = ie.IsEmriID
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        WHERE a.MusteriID = ?
        ORDER BY ts.TeshisTarihi DESC
        """,
        (musteri_id,),
    )

    faturalar = fetch_all(
        """
        SELECT
            f.FaturaID,
            f.FaturaNo,
            f.FaturaTarihi,
            f.GenelToplam,
            f.OdemeTipi,
            f.OdemeDurumu,
            a.Plaka
        FROM Faturalar f
        INNER JOIN IsEmirleri ie ON f.IsEmriID = ie.IsEmriID
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        WHERE a.MusteriID = ?
        ORDER BY f.FaturaID DESC
        """,
        (musteri_id,),
    )

    return render_template(
        "musteri_paneli.html",
        musteri=musteri,
        araclar=araclar,
        is_emirleri=is_emirleri,
        teshisler=teshisler,
        faturalar=faturalar,
    )


@auth_bp.route("/musteri-paneli/teshis/<int:teshis_id>/onayla", methods=["POST"])
def musteri_teshis_onayla(teshis_id):
    etkilenen = execute_query(
        """
        UPDATE ts
        SET ts.MusteriOnayi = 1
        FROM ArizaTeshisleri ts
        INNER JOIN IsEmirleri ie ON ts.IsEmriID = ie.IsEmriID
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        WHERE ts.TeshisID = ? AND m.KullaniciID = ?
        """,
        (teshis_id, session.get("kullanici_id")),
    )
    if etkilenen > 0:
        flash("Arıza teşhisi ve tahmini onarım maliyeti onaylandı.", "success")
    else:
        flash("Teşhis kaydı bulunamadı veya işlem yetkiniz yok.", "danger")
    return redirect(url_for("auth.musteri_paneli"))