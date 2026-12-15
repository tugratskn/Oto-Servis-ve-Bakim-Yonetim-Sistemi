IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'OtoServisDB')
BEGIN
    CREATE DATABASE OtoServisDB;
END
GO

USE OtoServisDB;
GO

-- 1. KULLANICILAR
CREATE TABLE Kullanicilar (
    KullaniciID INT IDENTITY(1,1) PRIMARY KEY,
    AdSoyad NVARCHAR(100) NOT NULL,
    Email NVARCHAR(120) NOT NULL UNIQUE,
    SifreHash NVARCHAR(255) NOT NULL,
    Telefon NVARCHAR(20) NULL,
    Rol NVARCHAR(20) NOT NULL CHECK (Rol IN ('Admin', 'Danisman', 'Teknisyen', 'Musteri')),
    AktifMi BIT NOT NULL DEFAULT 1,
    OlusturmaTarihi DATETIME NOT NULL DEFAULT GETDATE()
);
GO

-- 2. MUSTERILER
CREATE TABLE Musteriler (
    MusteriID INT IDENTITY(1,1) PRIMARY KEY,
    KullaniciID INT NULL,
    AdSoyad NVARCHAR(100) NOT NULL,
    Telefon NVARCHAR(20) NOT NULL,
    Email NVARCHAR(120) NULL,
    Adres NVARCHAR(250) NULL,
    KayitTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_Musteriler_Kullanicilar FOREIGN KEY (KullaniciID)
        REFERENCES Kullanicilar(KullaniciID)
);
GO

CREATE UNIQUE NONCLUSTERED INDEX UQ_Musteriler_KullaniciID
ON Musteriler(KullaniciID)
WHERE KullaniciID IS NOT NULL;
GO

-- 3. ARACLAR
CREATE TABLE Araclar (
    AracID INT IDENTITY(1,1) PRIMARY KEY,
    MusteriID INT NOT NULL,
    Plaka NVARCHAR(15) NOT NULL UNIQUE,
    Marka NVARCHAR(50) NOT NULL,
    Model NVARCHAR(50) NOT NULL,
    ModelYili INT NOT NULL CHECK (ModelYili BETWEEN 1950 AND 2030),
    SasiNo NVARCHAR(30) NULL,
    Kilometre INT NOT NULL DEFAULT 0 CHECK (Kilometre >= 0),
    YakitTipi NVARCHAR(20) NULL,
    CONSTRAINT FK_Araclar_Musteriler FOREIGN KEY (MusteriID)
        REFERENCES Musteriler(MusteriID)
);
GO

CREATE UNIQUE NONCLUSTERED INDEX UQ_Araclar_SasiNo
ON Araclar(SasiNo)
WHERE SasiNo IS NOT NULL;
GO

-- 4. IS EMIRLERI
CREATE TABLE IsEmirleri (
    IsEmriID INT IDENTITY(1,1) PRIMARY KEY,
    AracID INT NOT NULL,
    DanismanID INT NOT NULL,
    AtananTeknisyenID INT NULL,
    GirisTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    TahminiTeslimTarihi DATETIME NULL,
    CikisTarihi DATETIME NULL,
    GirisKilometre INT NOT NULL CHECK (GirisKilometre >= 0),
    MusteriSikayeti NVARCHAR(500) NOT NULL,
    Durum NVARCHAR(30) NOT NULL DEFAULT 'Bekliyor'
        CHECK (Durum IN ('Bekliyor', 'Teshis', 'Onarim', 'Teslime Hazir', 'Teslim Edildi', 'Iptal')),
    CONSTRAINT FK_IsEmirleri_Araclar FOREIGN KEY (AracID)
        REFERENCES Araclar(AracID),
    CONSTRAINT FK_IsEmirleri_Danisman FOREIGN KEY (DanismanID)
        REFERENCES Kullanicilar(KullaniciID),
    CONSTRAINT FK_IsEmirleri_Teknisyen FOREIGN KEY (AtananTeknisyenID)
        REFERENCES Kullanicilar(KullaniciID)
);
GO

-- 5. ARIZA TESHISLERI
CREATE TABLE ArizaTeshisleri (
    TeshisID INT IDENTITY(1,1) PRIMARY KEY,
    IsEmriID INT NOT NULL,
    TeknisyenID INT NOT NULL,
    TeshisAciklamasi NVARCHAR(500) NOT NULL,
    TahminiMaliyet DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (TahminiMaliyet >= 0),
    MusteriOnayi BIT NOT NULL DEFAULT 0,
    TeshisTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_ArizaTeshisleri_IsEmirleri FOREIGN KEY (IsEmriID)
        REFERENCES IsEmirleri(IsEmriID),
    CONSTRAINT FK_ArizaTeshisleri_Teknisyen FOREIGN KEY (TeknisyenID)
        REFERENCES Kullanicilar(KullaniciID)
);
GO

-- 6. ISCILIK KALEMLERI
CREATE TABLE IscilikKalemleri (
    IscilikID INT IDENTITY(1,1) PRIMARY KEY,
    IsEmriID INT NOT NULL,
    TeknisyenID INT NOT NULL,
    IslemAciklamasi NVARCHAR(250) NOT NULL,
    SureSaat DECIMAL(5,2) NOT NULL DEFAULT 1.00 CHECK (SureSaat > 0),
    IscilikUcreti DECIMAL(10,2) NOT NULL CHECK (IscilikUcreti >= 0),
    IslemTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_IscilikKalemleri_IsEmirleri FOREIGN KEY (IsEmriID)
        REFERENCES IsEmirleri(IsEmriID),
    CONSTRAINT FK_IscilikKalemleri_Teknisyen FOREIGN KEY (TeknisyenID)
        REFERENCES Kullanicilar(KullaniciID)
);
GO

-- 7. YEDEK PARCALAR
CREATE TABLE YedekParcalar (
    ParcaID INT IDENTITY(1,1) PRIMARY KEY,
    ParcaKodu NVARCHAR(40) NOT NULL UNIQUE,
    ParcaAdi NVARCHAR(120) NOT NULL,
    Kategori NVARCHAR(50) NULL,
    StokAdedi INT NOT NULL DEFAULT 0 CHECK (StokAdedi >= 0),
    KritikStokSeviyesi INT NOT NULL DEFAULT 5 CHECK (KritikStokSeviyesi >= 0),
    BirimFiyat DECIMAL(10,2) NOT NULL CHECK (BirimFiyat >= 0)
);
GO

-- 8. KULLANILAN PARCALAR
CREATE TABLE KullanilanParcalar (
    KullanimID INT IDENTITY(1,1) PRIMARY KEY,
    IsEmriID INT NOT NULL,
    ParcaID INT NOT NULL,
    Adet INT NOT NULL CHECK (Adet > 0),
    BirimFiyat DECIMAL(10,2) NOT NULL CHECK (BirimFiyat >= 0),
    EklenmeTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_KullanilanParcalar_IsEmirleri FOREIGN KEY (IsEmriID)
        REFERENCES IsEmirleri(IsEmriID),
    CONSTRAINT FK_KullanilanParcalar_YedekParcalar FOREIGN KEY (ParcaID)
        REFERENCES YedekParcalar(ParcaID)
);
GO

-- 9. FATURALAR
CREATE TABLE Faturalar (
    FaturaID INT IDENTITY(1,1) PRIMARY KEY,
    IsEmriID INT NOT NULL UNIQUE,
    FaturaNo NVARCHAR(30) NOT NULL UNIQUE,
    FaturaTarihi DATETIME NOT NULL DEFAULT GETDATE(),
    ParcaToplam DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (ParcaToplam >= 0),
    IscilikToplam DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (IscilikToplam >= 0),
    KdvOrani DECIMAL(5,2) NOT NULL DEFAULT 20.00,
    GenelToplam DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (GenelToplam >= 0),
    OdemeTipi NVARCHAR(30) NULL CHECK (OdemeTipi IN ('Nakit', 'Kredi Karti', 'Havale/EFT')),
    OdemeDurumu NVARCHAR(20) NOT NULL DEFAULT 'Odenmedi'
        CHECK (OdemeDurumu IN ('Odenmedi', 'Odendi')),
    CONSTRAINT FK_Faturalar_IsEmirleri FOREIGN KEY (IsEmriID)
        REFERENCES IsEmirleri(IsEmriID)
);
GO

-- TRIGGER 1: Parca kullanilinca stoktan otomatik dus
CREATE TRIGGER trg_KullanilanParca_StokDus
ON KullanilanParcalar
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM YedekParcalar yp
        INNER JOIN (
            SELECT ParcaID, SUM(Adet) AS ToplamAdet
            FROM inserted
            GROUP BY ParcaID
        ) i ON yp.ParcaID = i.ParcaID
        WHERE yp.StokAdedi < i.ToplamAdet
    )
    BEGIN
        RAISERROR('Yetersiz yedek parca stogu!', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    UPDATE yp
    SET yp.StokAdedi = yp.StokAdedi - i.ToplamAdet
    FROM YedekParcalar yp
    INNER JOIN (
        SELECT ParcaID, SUM(Adet) AS ToplamAdet
        FROM inserted
        GROUP BY ParcaID
    ) i ON yp.ParcaID = i.ParcaID;
END;
GO

-- TRIGGER 2: Kullanilan parca silinirse stoga iade et
CREATE TRIGGER trg_KullanilanParca_StokIade
ON KullanilanParcalar
AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE yp
    SET yp.StokAdedi = yp.StokAdedi + d.ToplamAdet
    FROM YedekParcalar yp
    INNER JOIN (
        SELECT ParcaID, SUM(Adet) AS ToplamAdet
        FROM deleted
        GROUP BY ParcaID
    ) d ON yp.ParcaID = d.ParcaID;
END;
GO