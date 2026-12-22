import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash
from db import execute_query, fetch_all, fetch_one

musteri_bp = Blueprint("musteri", __name__, url_prefix="/musteriler")


@musteri_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()

    if q:
        like_q = f"%{q}%"
        musteriler = fetch_all(
            """
            SELECT
                m.MusteriID,
                m.KullaniciID,
                m.AdSoyad,
                m.Telefon,
                m.Email,
                m.Adres,
                m.KayitTarihi,
                COUNT(a.AracID) AS AracSayisi
            FROM Musteriler m
            LEFT JOIN Araclar a ON m.MusteriID = a.MusteriID
            WHERE m.AdSoyad LIKE ? OR m.Telefon LIKE ? OR ISNULL(m.Email, '') LIKE ?
            GROUP BY m.MusteriID, m.KullaniciID, m.AdSoyad, m.Telefon, m.Email, m.Adres, m.KayitTarihi
            ORDER BY m.MusteriID DESC
            """,
            (like_q, like_q, like_q),
        )
    else:
        musteriler = fetch_all(
            """
            SELECT
                m.MusteriID,
                m.KullaniciID,
                m.AdSoyad,
                m.Telefon,
                m.Email,
                m.Adres,
                m.KayitTarihi,
                COUNT(a.AracID) AS AracSayisi
            FROM Musteriler m
            LEFT JOIN Araclar a ON m.MusteriID = a.MusteriID
            GROUP BY m.MusteriID, m.KullaniciID, m.AdSoyad, m.Telefon, m.Email, m.Adres, m.KayitTarihi
            ORDER BY m.MusteriID DESC
            """
        )

    return render_template("musteriler.html", musteriler=musteriler, q=q)


@musteri_bp.route("/yeni", methods=["GET", "POST"])
def ekle():
    if request.method == "POST":
        ad_soyad = request.form.get("ad_soyad", "").strip()
        telefon = request.form.get("telefon", "").strip()
        email = request.form.get("email", "").strip().lower() or None
        adres = request.form.get("adres", "").strip() or None
        sifre = request.form.get("sifre", "").strip()

        form_verisi = {
            "KullaniciID": None,
            "AdSoyad": ad_soyad,
            "Telefon": telefon,
            "Email": email or "",
            "Adres": adres or "",
        }

        if not ad_soyad or not telefon:
            flash("Ad Soyad ve Telefon alanları zorunludur.", "danger")
            return render_template("musteri_form.html", musteri=form_verisi, duzenleme=False)

        kullanici_id = None
        if sifre:
            if not email:
                flash("Müşteri paneli girişi açmak için E-posta alanı zorunludur.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=False)
            if len(sifre) < 6:
                flash("Giriş şifresi en az 6 karakter olmalıdır.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=False)

            try:
                execute_query(
                    """
                    INSERT INTO Kullanicilar (AdSoyad, Email, SifreHash, Telefon, Rol, AktifMi)
                    VALUES (?, ?, ?, ?, 'Musteri', 1)
                    """,
                    (ad_soyad, email, generate_password_hash(sifre), telefon),
                )
                yeni_kullanici = fetch_one(
                    "SELECT KullaniciID FROM Kullanicilar WHERE LOWER(Email) = ?",
                    (email,),
                )
                kullanici_id = yeni_kullanici["KullaniciID"] if yeni_kullanici else None
            except pyodbc.IntegrityError:
                flash("Bu e-posta adresi sistemde zaten kayıtlı.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=False)

        execute_query(
            """
            INSERT INTO Musteriler (KullaniciID, AdSoyad, Telefon, Email, Adres)
            VALUES (?, ?, ?, ?, ?)
            """,
            (kullanici_id, ad_soyad, telefon, email, adres),
        )

        if kullanici_id:
            flash(f"'{ad_soyad}' müşteri kaydı ve portal giriş hesabı oluşturuldu.", "success")
        else:
            flash(f"'{ad_soyad}' başarıyla kaydedildi.", "success")
        return redirect(url_for("musteri.liste"))

    return render_template("musteri_form.html", musteri=None, duzenleme=False)


@musteri_bp.route("/<int:musteri_id>/duzenle", methods=["GET", "POST"])
def duzenle(musteri_id):
    musteri = fetch_one(
        """
        SELECT MusteriID, KullaniciID, AdSoyad, Telefon, Email, Adres
        FROM Musteriler
        WHERE MusteriID = ?
        """,
        (musteri_id,),
    )
    if not musteri:
        flash("Müşteri kaydı bulunamadı.", "danger")
        return redirect(url_for("musteri.liste"))

    if request.method == "POST":
        ad_soyad = request.form.get("ad_soyad", "").strip()
        telefon = request.form.get("telefon", "").strip()
        email = request.form.get("email", "").strip().lower() or None
        adres = request.form.get("adres", "").strip() or None
        sifre = request.form.get("sifre", "").strip()

        form_verisi = {
            "MusteriID": musteri_id,
            "KullaniciID": musteri["KullaniciID"],
            "AdSoyad": ad_soyad,
            "Telefon": telefon,
            "Email": email or "",
            "Adres": adres or "",
        }

        if not ad_soyad or not telefon:
            flash("Ad Soyad ve Telefon alanları zorunludur.", "danger")
            return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

        if sifre and len(sifre) < 6:
            flash("Şifre en az 6 karakter olmalıdır.", "danger")
            return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

        kullanici_id = musteri["KullaniciID"]

        if kullanici_id:
            if not email:
                flash("Giriş hesabı bulunan müşterinin e-posta adresi boş bırakılamaz.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

            try:
                if sifre:
                    execute_query(
                        """
                        UPDATE Kullanicilar
                        SET AdSoyad = ?, Telefon = ?, Email = ?, SifreHash = ?
                        WHERE KullaniciID = ?
                        """,
                        (ad_soyad, telefon, email, generate_password_hash(sifre), kullanici_id),
                    )
                else:
                    execute_query(
                        """
                        UPDATE Kullanicilar
                        SET AdSoyad = ?, Telefon = ?, Email = ?
                        WHERE KullaniciID = ?
                        """,
                        (ad_soyad, telefon, email, kullanici_id),
                    )
            except pyodbc.IntegrityError:
                flash("Bu e-posta adresi başka bir kullanıcı hesabında kayıtlı.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)
        elif sifre:
            if not email:
                flash("Müşteri paneli girişi açmak için E-posta adresi girmelisiniz.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

            try:
                execute_query(
                    """
                    INSERT INTO Kullanicilar (AdSoyad, Email, SifreHash, Telefon, Rol, AktifMi)
                    VALUES (?, ?, ?, ?, 'Musteri', 1)
                    """,
                    (ad_soyad, email, generate_password_hash(sifre), telefon),
                )
                yeni_kullanici = fetch_one(
                    "SELECT KullaniciID FROM Kullanicilar WHERE LOWER(Email) = ?",
                    (email,),
                )
                kullanici_id = yeni_kullanici["KullaniciID"] if yeni_kullanici else None
            except pyodbc.IntegrityError:
                flash("Bu e-posta adresi başka bir kullanıcı hesabında kayıtlı.", "danger")
                return render_template("musteri_form.html", musteri=form_verisi, duzenleme=True)

        execute_query(
            """
            UPDATE Musteriler
            SET KullaniciID = ?, AdSoyad = ?, Telefon = ?, Email = ?, Adres = ?
            WHERE MusteriID = ?
            """,
            (kullanici_id, ad_soyad, telefon, email, adres, musteri_id),
        )

        if not musteri["KullaniciID"] and kullanici_id:
            flash("Müşteri bilgileri güncellendi ve portal giriş hesabı açıldı.", "success")
        else:
            flash("Müşteri ve hesap bilgileri güncellendi.", "success")
        return redirect(url_for("musteri.liste"))

    return render_template("musteri_form.html", musteri=musteri, duzenleme=True)


@musteri_bp.route("/<int:musteri_id>/sil", methods=["POST"])
def sil(musteri_id):
    arac_sayisi = fetch_one(
        "SELECT COUNT(*) AS Sayi FROM Araclar WHERE MusteriID = ?",
        (musteri_id,),
    )["Sayi"]

    if arac_sayisi > 0:
        flash(
            "Bu müşteriye ait kayıtlı araç bulunduğu için silinemez. Önce müşterinin araçlarını silmelisiniz.",
            "warning",
        )
        return redirect(url_for("musteri.liste"))

    musteri = fetch_one(
        "SELECT KullaniciID FROM Musteriler WHERE MusteriID = ?",
        (musteri_id,),
    )

    try:
        execute_query("DELETE FROM Musteriler WHERE MusteriID = ?", (musteri_id,))
        if musteri and musteri["KullaniciID"]:
            try:
                execute_query(
                    "DELETE FROM Kullanicilar WHERE KullaniciID = ? AND Rol = 'Musteri'",
                    (musteri["KullaniciID"],),
                )
            except pyodbc.IntegrityError:
                pass
        flash("Müşteri kaydı silindi.", "success")
    except pyodbc.IntegrityError:
        flash("İlişkili kayıtlar bulunduğu için müşteri silinemedi.", "danger")

    return redirect(url_for("musteri.liste"))