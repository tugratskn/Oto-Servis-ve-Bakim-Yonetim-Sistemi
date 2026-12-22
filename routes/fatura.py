from datetime import datetime
import pyodbc
from flask import Blueprint, flash, redirect, render_template, request, url_for
from db import execute_query, fetch_all, fetch_one

fatura_bp = Blueprint("fatura", __name__, url_prefix="/faturalar")

ODEME_TIPLERI = [
    ("Nakit", "Nakit"),
    ("Kredi Karti", "Kredi Kartı"),
    ("Havale/EFT", "Havale / EFT"),
]
GECERLI_ODEME_TIPLERI = {o[0] for o in ODEME_TIPLERI}
ODEME_TIPI_ETIKET = {o[0]: o[1] for o in ODEME_TIPLERI}

ODEME_DURUMLARI = [
    ("Odenmedi", "Ödenmedi"),
    ("Odendi", "Ödendi"),
]
GECERLI_ODEME_DURUMLARI = {d[0] for d in ODEME_DURUMLARI}


def _yeni_fatura_no():
    yil = datetime.now().year
    onek = f"FTR-{yil}-"
    son = fetch_one(
        """
        SELECT TOP 1 FaturaNo
        FROM Faturalar
        WHERE FaturaNo LIKE ?
        ORDER BY FaturaNo DESC
        """,
        (f"{onek}%",),
    )

    if son:
        try:
            sira = int(son["FaturaNo"].split("-")[-1]) + 1
        except ValueError:
            sira = 1
    else:
        sira = 1

    aday = f"{onek}{sira:04d}"
    while fetch_one("SELECT 1 AS Var FROM Faturalar WHERE FaturaNo = ?", (aday,)):
        sira += 1
        aday = f"{onek}{sira:04d}"

    return aday


def _tutarlari_hesapla(is_emri_id, kdv_orani):
    parca_toplam = float(
        fetch_one(
            """
            SELECT ISNULL(SUM(Adet * BirimFiyat), 0) AS Toplam
            FROM KullanilanParcalar
            WHERE IsEmriID = ?
            """,
            (is_emri_id,),
        )["Toplam"]
    )
    iscilik_toplam = float(
        fetch_one(
            """
            SELECT ISNULL(SUM(IscilikUcreti), 0) AS Toplam
            FROM IscilikKalemleri
            WHERE IsEmriID = ?
            """,
            (is_emri_id,),
        )["Toplam"]
    )
    ara_toplam = round(parca_toplam + iscilik_toplam, 2)
    genel_toplam = round(ara_toplam * (1 + kdv_orani / 100.0), 2)
    return round(parca_toplam, 2), round(iscilik_toplam, 2), genel_toplam


@fatura_bp.route("/")
def liste():
    q = request.args.get("q", "").strip()
    durum = request.args.get("durum", "").strip()

    kosullar = []
    parametreler = []

    if q:
        like_q = f"%{q}%"
        kosullar.append("(f.FaturaNo LIKE ? OR a.Plaka LIKE ? OR m.AdSoyad LIKE ?)")
        parametreler.extend([like_q, like_q, like_q])

    if durum in GECERLI_ODEME_DURUMLARI:
        kosullar.append("f.OdemeDurumu = ?")
        parametreler.append(durum)

    where_sql = f"WHERE {' AND '.join(kosullar)}" if kosullar else ""

    faturalar = fetch_all(
        f"""
        SELECT
            f.FaturaID,
            f.IsEmriID,
            f.FaturaNo,
            f.FaturaTarihi,
            f.ParcaToplam,
            f.IscilikToplam,
            f.KdvOrani,
            f.GenelToplam,
            f.OdemeTipi,
            f.OdemeDurumu,
            a.Plaka,
            a.Marka,
            a.Model,
            m.AdSoyad AS MusteriAdi
        FROM Faturalar f
        INNER JOIN IsEmirleri ie ON f.IsEmriID = ie.IsEmriID
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        {where_sql}
        ORDER BY f.FaturaID DESC
        """,
        tuple(parametreler),
    )

    ozet = fetch_one(
        """
        SELECT
            ISNULL(SUM(GenelToplam), 0) AS ToplamTutar,
            ISNULL(SUM(CASE WHEN OdemeDurumu = 'Odendi' THEN GenelToplam ELSE 0 END), 0) AS TahsilEdilen,
            ISNULL(SUM(CASE WHEN OdemeDurumu = 'Odenmedi' THEN GenelToplam ELSE 0 END), 0) AS Bekleyen
        FROM Faturalar
        """
    )

    return render_template(
        "faturalar.html",
        faturalar=faturalar,
        ozet=ozet,
        q=q,
        secili_durum=durum,
        odeme_tipi_etiket=ODEME_TIPI_ETIKET,
    )


@fatura_bp.route("/olustur/<int:is_emri_id>", methods=["POST"])
def olustur(is_emri_id):
    mevcut = fetch_one("SELECT FaturaID FROM Faturalar WHERE IsEmriID = ?", (is_emri_id,))
    if mevcut:
        flash("Bu iş emri için zaten fatura oluşturulmuş.", "info")
        return redirect(url_for("fatura.detay", fatura_id=mevcut["FaturaID"]))

    kdv_str = request.form.get("kdv_orani", "20").strip().replace(",", ".")
    odeme_tipi = request.form.get("odeme_tipi", "").strip() or None

    try:
        kdv_orani = float(kdv_str)
    except ValueError:
        kdv_orani = 20.0

    if kdv_orani < 0 or kdv_orani > 100:
        flash("KDV oranı 0 ile 100 arasında olmalıdır.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))

    if odeme_tipi and odeme_tipi not in GECERLI_ODEME_TIPLERI:
        odeme_tipi = None

    parca_toplam, iscilik_toplam, genel_toplam = _tutarlari_hesapla(is_emri_id, kdv_orani)
    fatura_no = _yeni_fatura_no()

    try:
        execute_query(
            """
            INSERT INTO Faturalar
                (IsEmriID, FaturaNo, ParcaToplam, IscilikToplam, KdvOrani, GenelToplam, OdemeTipi, OdemeDurumu)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Odenmedi')
            """,
            (
                is_emri_id,
                fatura_no,
                parca_toplam,
                iscilik_toplam,
                kdv_orani,
                genel_toplam,
                odeme_tipi,
            ),
        )
        yeni = fetch_one("SELECT FaturaID FROM Faturalar WHERE IsEmriID = ?", (is_emri_id,))
        flash(f"{fatura_no} numaralı fatura oluşturuldu.", "success")
        return redirect(url_for("fatura.detay", fatura_id=yeni["FaturaID"]))
    except pyodbc.IntegrityError:
        flash("Fatura oluşturulurken çakışma yaşandı.", "danger")
        return redirect(url_for("is_emri.detay", is_emri_id=is_emri_id))


@fatura_bp.route("/<int:fatura_id>")
def detay(fatura_id):
    fatura = fetch_one(
        """
        SELECT
            f.FaturaID,
            f.IsEmriID,
            f.FaturaNo,
            f.FaturaTarihi,
            f.ParcaToplam,
            f.IscilikToplam,
            f.KdvOrani,
            f.GenelToplam,
            f.OdemeTipi,
            f.OdemeDurumu,
            ie.GirisTarihi,
            ie.CikisTarihi,
            ie.GirisKilometre,
            ie.MusteriSikayeti,
            a.Plaka,
            a.Marka,
            a.Model,
            a.ModelYili,
            m.AdSoyad AS MusteriAdi,
            m.Telefon AS MusteriTelefon,
            m.Email AS MusteriEmail,
            m.Adres AS MusteriAdres
        FROM Faturalar f
        INNER JOIN IsEmirleri ie ON f.IsEmriID = ie.IsEmriID
        INNER JOIN Araclar a ON ie.AracID = a.AracID
        INNER JOIN Musteriler m ON a.MusteriID = m.MusteriID
        WHERE f.FaturaID = ?
        """,
        (fatura_id,),
    )
    if not fatura:
        flash("Fatura kaydı bulunamadı.", "danger")
        return redirect(url_for("fatura.liste"))

    kullanilan_parcalar = fetch_all(
        """
        SELECT
            kp.Adet,
            kp.BirimFiyat,
            (kp.Adet * kp.BirimFiyat) AS SatirToplam,
            yp.ParcaKodu,
            yp.ParcaAdi
        FROM KullanilanParcalar kp
        INNER JOIN YedekParcalar yp ON kp.ParcaID = yp.ParcaID
        WHERE kp.IsEmriID = ?
        ORDER BY kp.KullanimID ASC
        """,
        (fatura["IsEmriID"],),
    )

    iscilikler = fetch_all(
        """
        SELECT
            ik.IslemAciklamasi,
            ik.SureSaat,
            ik.IscilikUcreti,
            k.AdSoyad AS TeknisyenAdi
        FROM IscilikKalemleri ik
        INNER JOIN Kullanicilar k ON ik.TeknisyenID = k.KullaniciID
        WHERE ik.IsEmriID = ?
        ORDER BY ik.IscilikID ASC
        """,
        (fatura["IsEmriID"],),
    )

    ara_toplam = float(fatura["ParcaToplam"]) + float(fatura["IscilikToplam"])
    kdv_tutari = float(fatura["GenelToplam"]) - ara_toplam

    return render_template(
        "fatura_detay.html",
        fatura=fatura,
        kullanilan_parcalar=kullanilan_parcalar,
        iscilikler=iscilikler,
        ara_toplam=ara_toplam,
        kdv_tutari=kdv_tutari,
        odeme_tipleri=ODEME_TIPLERI,
        odeme_tipi_etiket=ODEME_TIPI_ETIKET,
    )


@fatura_bp.route("/<int:fatura_id>/odeme", methods=["POST"])
def odeme_guncelle(fatura_id):
    odeme_tipi = request.form.get("odeme_tipi", "").strip() or None
    odeme_durumu = request.form.get("odeme_durumu", "Odenmedi").strip()

    if odeme_durumu not in GECERLI_ODEME_DURUMLARI:
        flash("Geçersiz ödeme durumu.", "danger")
        return redirect(url_for("fatura.detay", fatura_id=fatura_id))

    if odeme_tipi and odeme_tipi not in GECERLI_ODEME_TIPLERI:
        flash("Geçersiz ödeme tipi.", "danger")
        return redirect(url_for("fatura.detay", fatura_id=fatura_id))

    if odeme_durumu == "Odendi" and not odeme_tipi:
        flash("Ödendi olarak işaretlemek için ödeme tipi seçmelisiniz.", "warning")
        return redirect(url_for("fatura.detay", fatura_id=fatura_id))

    execute_query(
        """
        UPDATE Faturalar
        SET OdemeTipi = ?, OdemeDurumu = ?
        WHERE FaturaID = ?
        """,
        (odeme_tipi, odeme_durumu, fatura_id),
    )
    flash("Fatura ödeme bilgileri güncellendi.", "success")
    return redirect(url_for("fatura.detay", fatura_id=fatura_id))


@fatura_bp.route("/<int:fatura_id>/yeniden-hesapla", methods=["POST"])
def yeniden_hesapla(fatura_id):
    fatura = fetch_one(
        "SELECT FaturaID, IsEmriID, KdvOrani, OdemeDurumu FROM Faturalar WHERE FaturaID = ?",
        (fatura_id,),
    )
    if not fatura:
        flash("Fatura bulunamadı.", "danger")
        return redirect(url_for("fatura.liste"))

    if fatura["OdemeDurumu"] == "Odendi":
        flash("Ödenmiş fatura tutarı yeniden hesaplanamaz.", "warning")
        return redirect(url_for("fatura.detay", fatura_id=fatura_id))

    parca_toplam, iscilik_toplam, genel_toplam = _tutarlari_hesapla(
        fatura["IsEmriID"], float(fatura["KdvOrani"])
    )
    execute_query(
        """
        UPDATE Faturalar
        SET ParcaToplam = ?, IscilikToplam = ?, GenelToplam = ?
        WHERE FaturaID = ?
        """,
        (parca_toplam, iscilik_toplam, genel_toplam, fatura_id),
    )
    flash("Fatura tutarları güncel parça ve işçilik kalemlerine göre yeniden hesaplandı.", "success")
    return redirect(url_for("fatura.detay", fatura_id=fatura_id))


@fatura_bp.route("/<int:fatura_id>/sil", methods=["POST"])
def sil(fatura_id):
    fatura = fetch_one(
        "SELECT FaturaNo, OdemeDurumu FROM Faturalar WHERE FaturaID = ?",
        (fatura_id,),
    )
    if not fatura:
        flash("Fatura bulunamadı.", "danger")
        return redirect(url_for("fatura.liste"))

    if fatura["OdemeDurumu"] == "Odendi":
        flash("Ödenmiş fatura silinemez.", "warning")
        return redirect(url_for("fatura.liste"))

    execute_query("DELETE FROM Faturalar WHERE FaturaID = ?", (fatura_id,))
    flash(f"{fatura['FaturaNo']} numaralı fatura silindi.", "success")
    return redirect(url_for("fatura.liste"))