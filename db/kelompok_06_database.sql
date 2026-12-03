-- =====================================================================
-- ChessHub - Chess Tournament Management System with Interactive Game Replay
-- Kelompok 6 | Sistem Basis Data | PostgreSQL 14+
-- Anggota : Browo Prawironegoro (01082250038)
--           Grama Quamatra Rahardian Baskara Mitra (01082250013)
--           Mark Benjamin Aldric Elisa Laloh (01082250009)
-- Berkas  : skema bersama (7 tabel, constraint, trigger, data contoh).
-- Jalankan lebih dulu, sebelum berkas studi kasus masing-masing anggota.
-- Aman dijalankan ulang: seluruh skema kelompok_06 dibuat ulang dari nol.
-- =====================================================================
DROP SCHEMA IF EXISTS kelompok_06 CASCADE;
CREATE SCHEMA kelompok_06;
SET search_path TO kelompok_06, public;

-- ---------------------------------------------------------------------
-- 1. Tabel
-- ---------------------------------------------------------------------

CREATE TABLE player (
    player_id   SERIAL       PRIMARY KEY,
    username    VARCHAR(50)  NOT NULL UNIQUE,
    full_name   VARCHAR(100) NOT NULL,
    country     VARCHAR(50),
    fide_rating INT          CHECK (fide_rating >= 0),
    title       VARCHAR(10)  CHECK (title IN ('GM','IM','FM','CM','NM','LM',
                                              'WGM','WIM','WFM','WCM','WNM','BOT'))
);

CREATE TABLE tournament (
    tournament_id     SERIAL       PRIMARY KEY,
    tournament_name   VARCHAR(100) NOT NULL,
    description       TEXT,
    format            VARCHAR(30)  NOT NULL DEFAULT 'swiss'
                      CHECK (format IN ('swiss')),
    location          VARCHAR(100),
    start_date        DATE         NOT NULL,
    end_date          DATE         NOT NULL,
    max_participants  INT          CHECK (max_participants > 0),
    total_rounds      INT          CHECK (total_rounds > 0),
    tournament_status VARCHAR(20)  NOT NULL DEFAULT 'upcoming'
                      CHECK (tournament_status IN ('upcoming','ongoing','completed','cancelled')),
    CONSTRAINT ck_tournament_dates CHECK (end_date >= start_date)
);

-- Relasi M:N player <-> tournament (PK komposit sekaligus FK)
CREATE TABLE registration (
    player_id           INT         NOT NULL REFERENCES player(player_id)         ON DELETE CASCADE,
    tournament_id       INT         NOT NULL REFERENCES tournament(tournament_id) ON DELETE CASCADE,
    registered_at       TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    registration_status VARCHAR(20) NOT NULL DEFAULT 'pending'
                        CHECK (registration_status IN ('pending','confirmed','withdrawn')),
    PRIMARY KEY (player_id, tournament_id)
);

CREATE TABLE round (
    round_id      SERIAL      PRIMARY KEY,
    tournament_id INT         NOT NULL REFERENCES tournament(tournament_id) ON DELETE CASCADE,
    round_number  INT         NOT NULL CHECK (round_number > 0),
    round_status  VARCHAR(20) NOT NULL DEFAULT 'pending'
                  CHECK (round_status IN ('pending','ongoing','completed')),
    CONSTRAINT uq_round_number UNIQUE (tournament_id, round_number)
);

-- Pemain yang mendapat bye pada suatu ronde (maks. 1 bye per ronde)
CREATE TABLE bye (
    round_id       INT          NOT NULL REFERENCES round(round_id)   ON DELETE CASCADE,
    player_id      INT          NOT NULL REFERENCES player(player_id),
    points_awarded NUMERIC(2,1) NOT NULL DEFAULT 1.0
                   CHECK (points_awarded IN (0, 0.5, 1)),
    PRIMARY KEY (round_id, player_id),
    CONSTRAINT uq_bye_round UNIQUE (round_id)
);

CREATE TABLE match (
    match_id        SERIAL      PRIMARY KEY,
    round_id        INT         NOT NULL REFERENCES round(round_id)   ON DELETE CASCADE,
    white_player_id INT         NOT NULL REFERENCES player(player_id),
    black_player_id INT         NOT NULL REFERENCES player(player_id),
    result          VARCHAR(7)  CHECK (result IN ('1-0','0-1','1/2-1/2')),
    match_status    VARCHAR(20) NOT NULL DEFAULT 'scheduled'
                    CHECK (match_status IN ('scheduled','ongoing','completed')),
    pgn_text        TEXT,
    -- Aturan 1: pemain putih dan hitam harus berbeda
    CONSTRAINT ck_match_players CHECK (white_player_id <> black_player_id),
    -- Aturan 2: result hanya boleh terisi jika match sudah completed ...
    CONSTRAINT ck_match_result  CHECK (result IS NULL OR match_status = 'completed'),
    -- ... dan match completed wajib punya result (agar klasemen tidak salah hitung)
    CONSTRAINT ck_match_completed_result CHECK (match_status <> 'completed' OR result IS NOT NULL)
);

CREATE TABLE move (
    move_id    SERIAL       PRIMARY KEY,
    match_id   INT          NOT NULL REFERENCES match(match_id)   ON DELETE CASCADE,
    ply_number INT          NOT NULL CHECK (ply_number > 0),
    notation   VARCHAR(10)  NOT NULL,
    fen_after  VARCHAR(100) NOT NULL,
    CONSTRAINT uq_move_ply UNIQUE (match_id, ply_number)
);

-- ---------------------------------------------------------------------
-- 2. Index pada kolom FK (PK/UNIQUE sudah otomatis ber-index)
-- ---------------------------------------------------------------------
CREATE INDEX idx_registration_tournament ON registration(tournament_id);
CREATE INDEX idx_bye_player              ON bye(player_id);
CREATE INDEX idx_match_round             ON match(round_id);
CREATE INDEX idx_match_white             ON match(white_player_id);
CREATE INDEX idx_match_black             ON match(black_player_id);

-- ---------------------------------------------------------------------
-- 3. Trigger aturan bisnis
--    3. Pemain di match/bye harus terdaftar (confirmed) di turnamen itu
--    4. Satu pemain maksimal 1 match ATAU 1 bye per ronde
--    5. Maksimal 1 bye per ronde (ditangani uq_bye_round)
--    6. Kuota turnamen tidak boleh terlampaui
--    7. round_number tidak boleh melebihi total_rounds
--
--    Baris round (atau tournament) dikunci dengan FOR UPDATE di awal trigger.
--    Dengan begitu dua sesi yang bekerja pada ronde/turnamen yang sama
--    dijalankan bergantian, sehingga pengecekan "sudah ada atau belum"
--    tidak bisa dilewati oleh transaksi yang berjalan bersamaan.
-- ---------------------------------------------------------------------

/* fn_check_match_rules
   Tujuan    : Trigger tabel match: pemain harus confirmed di
               turnamen ronde ini, dan tiap pemain maksimal satu
               match/bye per ronde.
   Parameter : -
   Kembalian : trigger (NEW)
   Pembuat   : Kelompok 6 */
CREATE OR REPLACE FUNCTION fn_check_match_rules() RETURNS trigger AS $$
DECLARE
    v_tournament_id INT;
    v_player        INT;
BEGIN
    SELECT tournament_id INTO v_tournament_id
    FROM round WHERE round_id = NEW.round_id FOR UPDATE;

    FOREACH v_player IN ARRAY ARRAY[NEW.white_player_id, NEW.black_player_id] LOOP
        -- Aturan 3
        IF NOT EXISTS (
            SELECT 1 FROM registration
            WHERE tournament_id = v_tournament_id
              AND player_id = v_player
              AND registration_status = 'confirmed'
        ) THEN
            RAISE EXCEPTION 'Pemain % belum terdaftar (confirmed) di turnamen %',
                v_player, v_tournament_id;
        END IF;

        -- Aturan 4: sudah punya match lain di ronde ini?
        IF EXISTS (
            SELECT 1 FROM match m
            WHERE m.round_id = NEW.round_id
              AND m.match_id <> COALESCE(NEW.match_id, -1)
              AND v_player IN (m.white_player_id, m.black_player_id)
        ) THEN
            RAISE EXCEPTION 'Pemain % sudah punya match lain di ronde %',
                v_player, NEW.round_id;
        END IF;

        -- Aturan 4: sudah punya bye di ronde ini?
        IF EXISTS (
            SELECT 1 FROM bye b
            WHERE b.round_id = NEW.round_id AND b.player_id = v_player
        ) THEN
            RAISE EXCEPTION 'Pemain % sudah mendapat bye di ronde %',
                v_player, NEW.round_id;
        END IF;
    END LOOP;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_match_rules
    BEFORE INSERT OR UPDATE OF round_id, white_player_id, black_player_id ON match
    FOR EACH ROW EXECUTE FUNCTION fn_check_match_rules();

/* fn_check_bye_rules
   Tujuan    : Trigger tabel bye: pemain harus confirmed dan belum
               punya match di ronde itu.
   Parameter : -
   Kembalian : trigger (NEW)
   Pembuat   : Kelompok 6 */
CREATE OR REPLACE FUNCTION fn_check_bye_rules() RETURNS trigger AS $$
DECLARE
    v_tournament_id INT;
BEGIN
    SELECT tournament_id INTO v_tournament_id
    FROM round WHERE round_id = NEW.round_id FOR UPDATE;

    -- Aturan 3
    IF NOT EXISTS (
        SELECT 1 FROM registration
        WHERE tournament_id = v_tournament_id
          AND player_id = NEW.player_id
          AND registration_status = 'confirmed'
    ) THEN
        RAISE EXCEPTION 'Pemain % belum terdaftar (confirmed) di turnamen %',
            NEW.player_id, v_tournament_id;
    END IF;

    -- Aturan 4: sudah punya match di ronde ini?
    IF EXISTS (
        SELECT 1 FROM match m
        WHERE m.round_id = NEW.round_id
          AND NEW.player_id IN (m.white_player_id, m.black_player_id)
    ) THEN
        RAISE EXCEPTION 'Pemain % sudah punya match di ronde %, tidak bisa bye',
            NEW.player_id, NEW.round_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_bye_rules
    BEFORE INSERT OR UPDATE OF round_id, player_id ON bye
    FOR EACH ROW EXECUTE FUNCTION fn_check_bye_rules();

-- Aturan 6: kuota turnamen. Peserta aktif = status pending atau confirmed.
/* fn_check_registration_capacity
   Tujuan    : Trigger tabel registration: peserta aktif
               (pending+confirmed) tidak boleh melebihi
               max_participants.
   Parameter : -
   Kembalian : trigger (NEW)
   Pembuat   : Kelompok 6 */
CREATE OR REPLACE FUNCTION fn_check_registration_capacity() RETURNS trigger AS $$
DECLARE
    v_max    INT;
    v_active INT;
BEGIN
    -- Hanya relevan jika baris ini menjadi peserta aktif
    IF NEW.registration_status NOT IN ('pending','confirmed') THEN
        RETURN NEW;
    END IF;
    -- Perubahan pending <-> confirmed tidak menambah jumlah peserta aktif
    IF TG_OP = 'UPDATE' AND OLD.registration_status IN ('pending','confirmed') THEN
        RETURN NEW;
    END IF;

    SELECT max_participants INTO v_max
    FROM tournament WHERE tournament_id = NEW.tournament_id FOR UPDATE;

    IF v_max IS NOT NULL THEN
        SELECT COUNT(*) INTO v_active
        FROM registration
        WHERE tournament_id = NEW.tournament_id
          AND registration_status IN ('pending','confirmed')
          AND player_id <> NEW.player_id;

        IF v_active >= v_max THEN
            RAISE EXCEPTION 'Kuota turnamen % penuh (maksimal % peserta)',
                NEW.tournament_id, v_max;
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_registration_capacity
    BEFORE INSERT OR UPDATE OF registration_status ON registration
    FOR EACH ROW EXECUTE FUNCTION fn_check_registration_capacity();

-- Aturan 7: nomor ronde tidak boleh melebihi total_rounds
/* fn_check_round_rules
   Tujuan    : Trigger tabel round: round_number tidak boleh
               melebihi total_rounds turnamen.
   Parameter : -
   Kembalian : trigger (NEW)
   Pembuat   : Kelompok 6 */
CREATE OR REPLACE FUNCTION fn_check_round_rules() RETURNS trigger AS $$
DECLARE
    v_total INT;
BEGIN
    SELECT total_rounds INTO v_total
    FROM tournament WHERE tournament_id = NEW.tournament_id;

    IF v_total IS NOT NULL AND NEW.round_number > v_total THEN
        RAISE EXCEPTION 'Nomor ronde % melebihi total ronde turnamen % (%)',
            NEW.round_number, NEW.tournament_id, v_total;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_round_rules
    BEFORE INSERT OR UPDATE OF round_number, tournament_id ON round
    FOR EACH ROW EXECUTE FUNCTION fn_check_round_rules();


-- ---------------------------------------------------------------------
-- 4. Data contoh
-- ---------------------------------------------------------------------
-- Data contoh (dihasilkan oleh gen_seed.py, deterministik, nama fiktif)

INSERT INTO player (player_id, username, full_name, country, fide_rating, title) VALUES
    (1, 'andi_k', 'Andi Kurniawan', 'Indonesia', 2210, 'FM'),
    (2, 'bella_s', 'Bella Saputri', 'Indonesia', 2050, 'CM'),
    (3, 'candra_w', 'Candra Wijaya', 'Malaysia', 1940, NULL),
    (4, 'dewi_l', 'Dewi Lestari', 'Indonesia', 1880, NULL),
    (5, 'eko_p', 'Eko Prasetyo', 'Indonesia', 1850, NULL),
    (6, 'fani_r', 'Fani Rahma', 'Indonesia', 1720, NULL),
    (7, 'gilang_m', 'Gilang Maulana', 'Indonesia', 1990, NULL),
    (8, 'hana_p', 'Hana Pertiwi', 'Indonesia', 1810, NULL),
    (9, 'indra_s', 'Indra Setiawan', 'Singapura', 2100, 'NM'),
    (10, 'joko_h', 'Joko Hartono', 'Indonesia', 1650, NULL),
    (11, 'kevin_t', 'Kevin Tanoto', 'Indonesia', 2005, 'NM'),
    (12, 'lina_a', 'Lina Anggraini', 'Indonesia', 1580, NULL),
    (13, 'michael_s', 'Michael Santoso', 'Indonesia', 2150, 'FM'),
    (14, 'nadia_r', 'Nadia Rahmawati', 'Indonesia', 1960, 'WCM'),
    (15, 'oscar_w', 'Oscar Wibowo', 'Indonesia', 1720, NULL),
    (16, 'putri_d', 'Putri Damayanti', 'Indonesia', 1490, NULL),
    (17, 'qori_f', 'Qori Fadhilah', 'Indonesia', 1680, NULL),
    (18, 'rizky_a', 'Rizky Aditya', 'Indonesia', 1790, NULL),
    (19, 'yoga_p', 'Yoga Pratama', 'Indonesia', 1920, 'CM'),
    (20, 'sinta_m', 'Sinta Maharani', 'Indonesia', 1560, NULL),
    (21, 'tito_b', 'Tito Bramantyo', 'Indonesia', 1700, NULL),
    (22, 'umar_z', 'Umar Zaki', 'Malaysia', 1840, NULL),
    (23, 'vina_k', 'Vina Kusuma', 'Indonesia', 1610, NULL),
    (24, 'wawan_h', 'Wawan Hidayat', 'Indonesia', 1530, NULL);

INSERT INTO tournament (tournament_id, tournament_name, description, location, start_date, end_date, max_participants, total_rounds, tournament_status) VALUES
    (1, 'Turnamen Catur Kampus 2026', 'Turnamen catur internal kampus, sistem Swiss 5 ronde', 'Gedung Serbaguna', '2026-10-10', '2026-10-12', 16, 5, 'completed'),
    (2, 'Rapid Cup Desember', 'Turnamen rapid akhir tahun, sistem Swiss 4 ronde', 'Aula Utama', '2026-12-01', '2026-12-05', 12, 4, 'ongoing'),
    (3, 'Open Catur Januari', 'Turnamen terbuka awal tahun, pendaftaran sedang dibuka', 'Lapangan Indoor', '2027-01-17', '2027-01-18', 8, 3, 'upcoming');

INSERT INTO registration (player_id, tournament_id, registered_at, registration_status) VALUES
    (1, 1, '2026-09-20 09:00:00', 'confirmed'),
    (2, 1, '2026-09-20 10:07:00', 'confirmed'),
    (3, 1, '2026-09-20 11:14:00', 'confirmed'),
    (4, 1, '2026-09-20 12:21:00', 'confirmed'),
    (5, 1, '2026-09-20 13:28:00', 'confirmed'),
    (6, 1, '2026-09-20 14:35:00', 'withdrawn'),
    (7, 1, '2026-09-20 15:42:00', 'confirmed'),
    (8, 1, '2026-09-20 16:49:00', 'confirmed'),
    (9, 1, '2026-09-20 09:56:00', 'confirmed'),
    (10, 1, '2026-09-20 10:03:00', 'withdrawn'),
    (11, 1, '2026-09-20 11:10:00', 'confirmed'),
    (13, 1, '2026-09-20 12:17:00', 'confirmed'),
    (14, 1, '2026-09-20 13:24:00', 'confirmed'),
    (1, 2, '2026-11-10 09:00:00', 'confirmed'),
    (2, 2, '2026-11-10 10:07:00', 'confirmed'),
    (3, 2, '2026-11-10 11:14:00', 'confirmed'),
    (5, 2, '2026-11-10 12:21:00', 'withdrawn'),
    (7, 2, '2026-11-10 13:28:00', 'confirmed'),
    (8, 2, '2026-11-10 14:35:00', 'confirmed'),
    (11, 2, '2026-11-10 15:42:00', 'confirmed'),
    (13, 2, '2026-11-10 16:49:00', 'confirmed'),
    (14, 2, '2026-11-10 09:56:00', 'confirmed'),
    (19, 2, '2026-11-10 10:03:00', 'confirmed'),
    (1, 3, '2026-11-25 09:00:00', 'confirmed'),
    (4, 3, '2026-11-25 10:07:00', 'confirmed'),
    (15, 3, '2026-11-25 11:14:00', 'confirmed'),
    (6, 3, '2026-11-25 12:21:00', 'pending'),
    (12, 3, '2026-11-25 13:28:00', 'pending'),
    (17, 3, '2026-11-25 14:35:00', 'pending'),
    (16, 3, '2026-11-25 15:42:00', 'withdrawn');

INSERT INTO round (round_id, tournament_id, round_number, round_status) VALUES
    (1, 1, 1, 'completed'),
    (2, 1, 2, 'completed'),
    (3, 1, 3, 'completed'),
    (4, 1, 4, 'completed'),
    (5, 1, 5, 'completed'),
    (6, 2, 1, 'completed'),
    (7, 2, 2, 'ongoing');

INSERT INTO match (match_id, round_id, white_player_id, black_player_id, result, match_status, pgn_text) VALUES
    (1, 1, 1, 13, '1-0', 'completed', '1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0'),
    (2, 1, 9, 2, '0-1', 'completed', '1. f3 e5 2. g4 Qh4# 0-1'),
    (3, 1, 11, 7, '1/2-1/2', 'completed', NULL),
    (4, 1, 3, 14, '1-0', 'completed', NULL),
    (5, 1, 5, 4, '1-0', 'completed', NULL),
    (6, 2, 2, 1, '1-0', 'completed', '1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0'),
    (7, 2, 5, 3, '0-1', 'completed', NULL),
    (8, 2, 8, 11, '0-1', 'completed', NULL),
    (9, 2, 13, 7, '1-0', 'completed', NULL),
    (10, 2, 14, 9, '0-1', 'completed', NULL),
    (11, 3, 3, 2, '1-0', 'completed', '1. e4 e5 2. f4 exf4 3. Bc4 Qh4+ 4. Kf1 b5 5. Bxb5 Nf6 6. Nf3 Qh6 7. d3 Nh5 8. Nh4 Qg5 9. Nf5 c6 10. g4 Nf6 11. Rg1 cxb5 12. h4 Qg6 13. h5 Qg5 14. Qf3 Ng8 15. Bxf4 Qf6 16. Nc3 Bc5 17. Nd5 Qxb2 18. Bd6 Bxg1 19. e5 Qxa1+ 20. Ke2 Na6 21. Nxg7+ Kd8 22. Qf6+ Nxf6 23. Be7# 1-0'),
    (12, 3, 11, 1, '0-1', 'completed', NULL),
    (13, 3, 13, 9, '1-0', 'completed', NULL),
    (14, 3, 4, 8, '0-1', 'completed', NULL),
    (15, 3, 7, 5, '1-0', 'completed', NULL),
    (16, 4, 1, 3, '1-0', 'completed', '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. c3 Ba5 6. d4 exd4 7. O-O d3 8. Qb3 Qf6 9. e5 Qg6 10. Re1 Nge7 11. Ba3 b5 12. Qxb5 Rb8 13. Qa4 Bb6 14. Nbd2 Bb7 15. Ne4 Qf5 16. Bxd3 Qh5 17. Nf6+ gxf6 18. exf6 Rg8 19. Rad1 Qxf3 20. Rxe7+ Nxe7 21. Qxd7+ Kxd7 22. Bf5+ Ke8 23. Bd7+ Kf8 24. Bxe7# 1-0'),
    (17, 4, 2, 13, '1-0', 'completed', NULL),
    (18, 4, 8, 7, '0-1', 'completed', NULL),
    (19, 4, 9, 11, '1/2-1/2', 'completed', NULL),
    (20, 4, 14, 4, '1-0', 'completed', NULL),
    (21, 5, 7, 1, '0-1', 'completed', NULL),
    (22, 5, 11, 2, '0-1', 'completed', NULL),
    (23, 5, 3, 8, '0-1', 'completed', NULL),
    (24, 5, 4, 13, '1-0', 'completed', NULL),
    (25, 5, 5, 14, '0-1', 'completed', NULL),
    (26, 6, 1, 13, '0-1', 'completed', NULL),
    (27, 6, 11, 2, '1/2-1/2', 'completed', NULL),
    (28, 6, 7, 14, '1-0', 'completed', NULL),
    (29, 6, 3, 19, '1/2-1/2', 'completed', NULL),
    (30, 7, 13, 7, '1-0', 'completed', NULL),
    (31, 7, 8, 2, '1/2-1/2', 'completed', NULL),
    (32, 7, 3, 11, NULL, 'ongoing', NULL),
    (33, 7, 19, 1, NULL, 'ongoing', NULL);

INSERT INTO bye (round_id, player_id, points_awarded) VALUES
    (1, 8, 1.0),
    (2, 4, 1.0),
    (3, 14, 1.0),
    (4, 5, 1.0),
    (5, 9, 1.0),
    (6, 8, 1.0),
    (7, 14, 1.0);

INSERT INTO move (match_id, ply_number, notation, fen_after) VALUES
    (1, 1, 'e4', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'),
    (1, 2, 'e5', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'),
    (1, 3, 'Nf3', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2'),
    (1, 4, 'd6', 'rnbqkbnr/ppp2ppp/3p4/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3'),
    (1, 5, 'd4', 'rnbqkbnr/ppp2ppp/3p4/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R b KQkq - 0 3'),
    (1, 6, 'Bg4', 'rn1qkbnr/ppp2ppp/3p4/4p3/3PP1b1/5N2/PPP2PPP/RNBQKB1R w KQkq - 1 4'),
    (1, 7, 'dxe5', 'rn1qkbnr/ppp2ppp/3p4/4P3/4P1b1/5N2/PPP2PPP/RNBQKB1R b KQkq - 0 4'),
    (1, 8, 'Bxf3', 'rn1qkbnr/ppp2ppp/3p4/4P3/4P3/5b2/PPP2PPP/RNBQKB1R w KQkq - 0 5'),
    (1, 9, 'Qxf3', 'rn1qkbnr/ppp2ppp/3p4/4P3/4P3/5Q2/PPP2PPP/RNB1KB1R b KQkq - 0 5'),
    (1, 10, 'dxe5', 'rn1qkbnr/ppp2ppp/8/4p3/4P3/5Q2/PPP2PPP/RNB1KB1R w KQkq - 0 6'),
    (1, 11, 'Bc4', 'rn1qkbnr/ppp2ppp/8/4p3/2B1P3/5Q2/PPP2PPP/RNB1K2R b KQkq - 1 6'),
    (1, 12, 'Nf6', 'rn1qkb1r/ppp2ppp/5n2/4p3/2B1P3/5Q2/PPP2PPP/RNB1K2R w KQkq - 2 7'),
    (1, 13, 'Qb3', 'rn1qkb1r/ppp2ppp/5n2/4p3/2B1P3/1Q6/PPP2PPP/RNB1K2R b KQkq - 3 7'),
    (1, 14, 'Qe7', 'rn2kb1r/ppp1qppp/5n2/4p3/2B1P3/1Q6/PPP2PPP/RNB1K2R w KQkq - 4 8'),
    (1, 15, 'Nc3', 'rn2kb1r/ppp1qppp/5n2/4p3/2B1P3/1QN5/PPP2PPP/R1B1K2R b KQkq - 5 8'),
    (1, 16, 'c6', 'rn2kb1r/pp2qppp/2p2n2/4p3/2B1P3/1QN5/PPP2PPP/R1B1K2R w KQkq - 0 9'),
    (1, 17, 'Bg5', 'rn2kb1r/pp2qppp/2p2n2/4p1B1/2B1P3/1QN5/PPP2PPP/R3K2R b KQkq - 1 9'),
    (1, 18, 'b5', 'rn2kb1r/p3qppp/2p2n2/1p2p1B1/2B1P3/1QN5/PPP2PPP/R3K2R w KQkq - 0 10'),
    (1, 19, 'Nxb5', 'rn2kb1r/p3qppp/2p2n2/1N2p1B1/2B1P3/1Q6/PPP2PPP/R3K2R b KQkq - 0 10'),
    (1, 20, 'cxb5', 'rn2kb1r/p3qppp/5n2/1p2p1B1/2B1P3/1Q6/PPP2PPP/R3K2R w KQkq - 0 11'),
    (1, 21, 'Bxb5+', 'rn2kb1r/p3qppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/R3K2R b KQkq - 0 11'),
    (1, 22, 'Nbd7', 'r3kb1r/p2nqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/R3K2R w KQkq - 1 12'),
    (1, 23, 'O-O-O', 'r3kb1r/p2nqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR3R b kq - 2 12'),
    (1, 24, 'Rd8', '3rkb1r/p2nqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR3R w k - 3 13'),
    (1, 25, 'Rxd7', '3rkb1r/p2Rqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2K4R b k - 0 13'),
    (1, 26, 'Rxd7', '4kb1r/p2rqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2K4R w k - 0 14'),
    (1, 27, 'Rd1', '4kb1r/p2rqppp/5n2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR4 b k - 1 14'),
    (1, 28, 'Qe6', '4kb1r/p2r1ppp/4qn2/1B2p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 2 15'),
    (1, 29, 'Bxd7+', '4kb1r/p2B1ppp/4qn2/4p1B1/4P3/1Q6/PPP2PPP/2KR4 b k - 0 15'),
    (1, 30, 'Nxd7', '4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16'),
    (1, 31, 'Qb8+', '1Q2kb1r/p2n1ppp/4q3/4p1B1/4P3/8/PPP2PPP/2KR4 b k - 1 16'),
    (1, 32, 'Nxb8', '1n2kb1r/p4ppp/4q3/4p1B1/4P3/8/PPP2PPP/2KR4 w k - 0 17'),
    (1, 33, 'Rd8#', '1n1Rkb1r/p4ppp/4q3/4p1B1/4P3/8/PPP2PPP/2K5 b k - 1 17'),
    (2, 1, 'f3', 'rnbqkbnr/pppppppp/8/8/8/5P2/PPPPP1PP/RNBQKBNR b KQkq - 0 1'),
    (2, 2, 'e5', 'rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2'),
    (2, 3, 'g4', 'rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2'),
    (2, 4, 'Qh4#', 'rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'),
    (6, 1, 'e4', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'),
    (6, 2, 'e5', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'),
    (6, 3, 'Bc4', 'rnbqkbnr/pppp1ppp/8/4p3/2B1P3/8/PPPP1PPP/RNBQK1NR b KQkq - 1 2'),
    (6, 4, 'Nc6', 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/8/PPPP1PPP/RNBQK1NR w KQkq - 2 3'),
    (6, 5, 'Qh5', 'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3'),
    (6, 6, 'Nf6', 'r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4'),
    (6, 7, 'Qxf7#', 'r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4'),
    (11, 1, 'e4', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'),
    (11, 2, 'e5', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'),
    (11, 3, 'f4', 'rnbqkbnr/pppp1ppp/8/4p3/4PP2/8/PPPP2PP/RNBQKBNR b KQkq - 0 2'),
    (11, 4, 'exf4', 'rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3'),
    (11, 5, 'Bc4', 'rnbqkbnr/pppp1ppp/8/8/2B1Pp2/8/PPPP2PP/RNBQK1NR b KQkq - 1 3'),
    (11, 6, 'Qh4+', 'rnb1kbnr/pppp1ppp/8/8/2B1Pp1q/8/PPPP2PP/RNBQK1NR w KQkq - 2 4'),
    (11, 7, 'Kf1', 'rnb1kbnr/pppp1ppp/8/8/2B1Pp1q/8/PPPP2PP/RNBQ1KNR b kq - 3 4'),
    (11, 8, 'b5', 'rnb1kbnr/p1pp1ppp/8/1p6/2B1Pp1q/8/PPPP2PP/RNBQ1KNR w kq - 0 5'),
    (11, 9, 'Bxb5', 'rnb1kbnr/p1pp1ppp/8/1B6/4Pp1q/8/PPPP2PP/RNBQ1KNR b kq - 0 5'),
    (11, 10, 'Nf6', 'rnb1kb1r/p1pp1ppp/5n2/1B6/4Pp1q/8/PPPP2PP/RNBQ1KNR w kq - 1 6'),
    (11, 11, 'Nf3', 'rnb1kb1r/p1pp1ppp/5n2/1B6/4Pp1q/5N2/PPPP2PP/RNBQ1K1R b kq - 2 6'),
    (11, 12, 'Qh6', 'rnb1kb1r/p1pp1ppp/5n1q/1B6/4Pp2/5N2/PPPP2PP/RNBQ1K1R w kq - 3 7'),
    (11, 13, 'd3', 'rnb1kb1r/p1pp1ppp/5n1q/1B6/4Pp2/3P1N2/PPP3PP/RNBQ1K1R b kq - 0 7'),
    (11, 14, 'Nh5', 'rnb1kb1r/p1pp1ppp/7q/1B5n/4Pp2/3P1N2/PPP3PP/RNBQ1K1R w kq - 1 8'),
    (11, 15, 'Nh4', 'rnb1kb1r/p1pp1ppp/7q/1B5n/4Pp1N/3P4/PPP3PP/RNBQ1K1R b kq - 2 8'),
    (11, 16, 'Qg5', 'rnb1kb1r/p1pp1ppp/8/1B4qn/4Pp1N/3P4/PPP3PP/RNBQ1K1R w kq - 3 9'),
    (11, 17, 'Nf5', 'rnb1kb1r/p1pp1ppp/8/1B3Nqn/4Pp2/3P4/PPP3PP/RNBQ1K1R b kq - 4 9'),
    (11, 18, 'c6', 'rnb1kb1r/p2p1ppp/2p5/1B3Nqn/4Pp2/3P4/PPP3PP/RNBQ1K1R w kq - 0 10'),
    (11, 19, 'g4', 'rnb1kb1r/p2p1ppp/2p5/1B3Nqn/4PpP1/3P4/PPP4P/RNBQ1K1R b kq g3 0 10'),
    (11, 20, 'Nf6', 'rnb1kb1r/p2p1ppp/2p2n2/1B3Nq1/4PpP1/3P4/PPP4P/RNBQ1K1R w kq - 1 11'),
    (11, 21, 'Rg1', 'rnb1kb1r/p2p1ppp/2p2n2/1B3Nq1/4PpP1/3P4/PPP4P/RNBQ1KR1 b kq - 2 11'),
    (11, 22, 'cxb5', 'rnb1kb1r/p2p1ppp/5n2/1p3Nq1/4PpP1/3P4/PPP4P/RNBQ1KR1 w kq - 0 12'),
    (11, 23, 'h4', 'rnb1kb1r/p2p1ppp/5n2/1p3Nq1/4PpPP/3P4/PPP5/RNBQ1KR1 b kq - 0 12'),
    (11, 24, 'Qg6', 'rnb1kb1r/p2p1ppp/5nq1/1p3N2/4PpPP/3P4/PPP5/RNBQ1KR1 w kq - 1 13'),
    (11, 25, 'h5', 'rnb1kb1r/p2p1ppp/5nq1/1p3N1P/4PpP1/3P4/PPP5/RNBQ1KR1 b kq - 0 13'),
    (11, 26, 'Qg5', 'rnb1kb1r/p2p1ppp/5n2/1p3NqP/4PpP1/3P4/PPP5/RNBQ1KR1 w kq - 1 14'),
    (11, 27, 'Qf3', 'rnb1kb1r/p2p1ppp/5n2/1p3NqP/4PpP1/3P1Q2/PPP5/RNB2KR1 b kq - 2 14'),
    (11, 28, 'Ng8', 'rnb1kbnr/p2p1ppp/8/1p3NqP/4PpP1/3P1Q2/PPP5/RNB2KR1 w kq - 3 15'),
    (11, 29, 'Bxf4', 'rnb1kbnr/p2p1ppp/8/1p3NqP/4PBP1/3P1Q2/PPP5/RN3KR1 b kq - 0 15'),
    (11, 30, 'Qf6', 'rnb1kbnr/p2p1ppp/5q2/1p3N1P/4PBP1/3P1Q2/PPP5/RN3KR1 w kq - 1 16'),
    (11, 31, 'Nc3', 'rnb1kbnr/p2p1ppp/5q2/1p3N1P/4PBP1/2NP1Q2/PPP5/R4KR1 b kq - 2 16'),
    (11, 32, 'Bc5', 'rnb1k1nr/p2p1ppp/5q2/1pb2N1P/4PBP1/2NP1Q2/PPP5/R4KR1 w kq - 3 17'),
    (11, 33, 'Nd5', 'rnb1k1nr/p2p1ppp/5q2/1pbN1N1P/4PBP1/3P1Q2/PPP5/R4KR1 b kq - 4 17'),
    (11, 34, 'Qxb2', 'rnb1k1nr/p2p1ppp/8/1pbN1N1P/4PBP1/3P1Q2/PqP5/R4KR1 w kq - 0 18'),
    (11, 35, 'Bd6', 'rnb1k1nr/p2p1ppp/3B4/1pbN1N1P/4P1P1/3P1Q2/PqP5/R4KR1 b kq - 1 18'),
    (11, 36, 'Bxg1', 'rnb1k1nr/p2p1ppp/3B4/1p1N1N1P/4P1P1/3P1Q2/PqP5/R4Kb1 w kq - 0 19'),
    (11, 37, 'e5', 'rnb1k1nr/p2p1ppp/3B4/1p1NPN1P/6P1/3P1Q2/PqP5/R4Kb1 b kq - 0 19'),
    (11, 38, 'Qxa1+', 'rnb1k1nr/p2p1ppp/3B4/1p1NPN1P/6P1/3P1Q2/P1P5/q4Kb1 w kq - 0 20'),
    (11, 39, 'Ke2', 'rnb1k1nr/p2p1ppp/3B4/1p1NPN1P/6P1/3P1Q2/P1P1K3/q5b1 b kq - 1 20'),
    (11, 40, 'Na6', 'r1b1k1nr/p2p1ppp/n2B4/1p1NPN1P/6P1/3P1Q2/P1P1K3/q5b1 w kq - 2 21'),
    (11, 41, 'Nxg7+', 'r1b1k1nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 b kq - 0 21'),
    (11, 42, 'Kd8', 'r1bk2nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 w - - 1 22'),
    (11, 43, 'Qf6+', 'r1bk2nr/p2p1pNp/n2B1Q2/1p1NP2P/6P1/3P4/P1P1K3/q5b1 b - - 2 22'),
    (11, 44, 'Nxf6', 'r1bk3r/p2p1pNp/n2B1n2/1p1NP2P/6P1/3P4/P1P1K3/q5b1 w - - 0 23'),
    (11, 45, 'Be7#', 'r1bk3r/p2pBpNp/n4n2/1p1NP2P/6P1/3P4/P1P1K3/q5b1 b - - 1 23'),
    (16, 1, 'e4', 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'),
    (16, 2, 'e5', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'),
    (16, 3, 'Nf3', 'rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2'),
    (16, 4, 'Nc6', 'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3'),
    (16, 5, 'Bc4', 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3'),
    (16, 6, 'Bc5', 'r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4'),
    (16, 7, 'b4', 'r1bqk1nr/pppp1ppp/2n5/2b1p3/1PB1P3/5N2/P1PP1PPP/RNBQK2R b KQkq - 0 4'),
    (16, 8, 'Bxb4', 'r1bqk1nr/pppp1ppp/2n5/4p3/1bB1P3/5N2/P1PP1PPP/RNBQK2R w KQkq - 0 5'),
    (16, 9, 'c3', 'r1bqk1nr/pppp1ppp/2n5/4p3/1bB1P3/2P2N2/P2P1PPP/RNBQK2R b KQkq - 0 5'),
    (16, 10, 'Ba5', 'r1bqk1nr/pppp1ppp/2n5/b3p3/2B1P3/2P2N2/P2P1PPP/RNBQK2R w KQkq - 1 6'),
    (16, 11, 'd4', 'r1bqk1nr/pppp1ppp/2n5/b3p3/2BPP3/2P2N2/P4PPP/RNBQK2R b KQkq - 0 6'),
    (16, 12, 'exd4', 'r1bqk1nr/pppp1ppp/2n5/b7/2BpP3/2P2N2/P4PPP/RNBQK2R w KQkq - 0 7'),
    (16, 13, 'O-O', 'r1bqk1nr/pppp1ppp/2n5/b7/2BpP3/2P2N2/P4PPP/RNBQ1RK1 b kq - 1 7'),
    (16, 14, 'd3', 'r1bqk1nr/pppp1ppp/2n5/b7/2B1P3/2Pp1N2/P4PPP/RNBQ1RK1 w kq - 0 8'),
    (16, 15, 'Qb3', 'r1bqk1nr/pppp1ppp/2n5/b7/2B1P3/1QPp1N2/P4PPP/RNB2RK1 b kq - 1 8'),
    (16, 16, 'Qf6', 'r1b1k1nr/pppp1ppp/2n2q2/b7/2B1P3/1QPp1N2/P4PPP/RNB2RK1 w kq - 2 9'),
    (16, 17, 'e5', 'r1b1k1nr/pppp1ppp/2n2q2/b3P3/2B5/1QPp1N2/P4PPP/RNB2RK1 b kq - 0 9'),
    (16, 18, 'Qg6', 'r1b1k1nr/pppp1ppp/2n3q1/b3P3/2B5/1QPp1N2/P4PPP/RNB2RK1 w kq - 1 10'),
    (16, 19, 'Re1', 'r1b1k1nr/pppp1ppp/2n3q1/b3P3/2B5/1QPp1N2/P4PPP/RNB1R1K1 b kq - 2 10'),
    (16, 20, 'Nge7', 'r1b1k2r/ppppnppp/2n3q1/b3P3/2B5/1QPp1N2/P4PPP/RNB1R1K1 w kq - 3 11'),
    (16, 21, 'Ba3', 'r1b1k2r/ppppnppp/2n3q1/b3P3/2B5/BQPp1N2/P4PPP/RN2R1K1 b kq - 4 11'),
    (16, 22, 'b5', 'r1b1k2r/p1ppnppp/2n3q1/bp2P3/2B5/BQPp1N2/P4PPP/RN2R1K1 w kq - 0 12'),
    (16, 23, 'Qxb5', 'r1b1k2r/p1ppnppp/2n3q1/bQ2P3/2B5/B1Pp1N2/P4PPP/RN2R1K1 b kq - 0 12'),
    (16, 24, 'Rb8', '1rb1k2r/p1ppnppp/2n3q1/bQ2P3/2B5/B1Pp1N2/P4PPP/RN2R1K1 w k - 1 13'),
    (16, 25, 'Qa4', '1rb1k2r/p1ppnppp/2n3q1/b3P3/Q1B5/B1Pp1N2/P4PPP/RN2R1K1 b k - 2 13'),
    (16, 26, 'Bb6', '1rb1k2r/p1ppnppp/1bn3q1/4P3/Q1B5/B1Pp1N2/P4PPP/RN2R1K1 w k - 3 14'),
    (16, 27, 'Nbd2', '1rb1k2r/p1ppnppp/1bn3q1/4P3/Q1B5/B1Pp1N2/P2N1PPP/R3R1K1 b k - 4 14'),
    (16, 28, 'Bb7', '1r2k2r/pbppnppp/1bn3q1/4P3/Q1B5/B1Pp1N2/P2N1PPP/R3R1K1 w k - 5 15'),
    (16, 29, 'Ne4', '1r2k2r/pbppnppp/1bn3q1/4P3/Q1B1N3/B1Pp1N2/P4PPP/R3R1K1 b k - 6 15'),
    (16, 30, 'Qf5', '1r2k2r/pbppnppp/1bn5/4Pq2/Q1B1N3/B1Pp1N2/P4PPP/R3R1K1 w k - 7 16'),
    (16, 31, 'Bxd3', '1r2k2r/pbppnppp/1bn5/4Pq2/Q3N3/B1PB1N2/P4PPP/R3R1K1 b k - 0 16'),
    (16, 32, 'Qh5', '1r2k2r/pbppnppp/1bn5/4P2q/Q3N3/B1PB1N2/P4PPP/R3R1K1 w k - 1 17'),
    (16, 33, 'Nf6+', '1r2k2r/pbppnppp/1bn2N2/4P2q/Q7/B1PB1N2/P4PPP/R3R1K1 b k - 2 17'),
    (16, 34, 'gxf6', '1r2k2r/pbppnp1p/1bn2p2/4P2q/Q7/B1PB1N2/P4PPP/R3R1K1 w k - 0 18'),
    (16, 35, 'exf6', '1r2k2r/pbppnp1p/1bn2P2/7q/Q7/B1PB1N2/P4PPP/R3R1K1 b k - 0 18'),
    (16, 36, 'Rg8', '1r2k1r1/pbppnp1p/1bn2P2/7q/Q7/B1PB1N2/P4PPP/R3R1K1 w - - 1 19'),
    (16, 37, 'Rad1', '1r2k1r1/pbppnp1p/1bn2P2/7q/Q7/B1PB1N2/P4PPP/3RR1K1 b - - 2 19'),
    (16, 38, 'Qxf3', '1r2k1r1/pbppnp1p/1bn2P2/8/Q7/B1PB1q2/P4PPP/3RR1K1 w - - 0 20'),
    (16, 39, 'Rxe7+', '1r2k1r1/pbppRp1p/1bn2P2/8/Q7/B1PB1q2/P4PPP/3R2K1 b - - 0 20'),
    (16, 40, 'Nxe7', '1r2k1r1/pbppnp1p/1b3P2/8/Q7/B1PB1q2/P4PPP/3R2K1 w - - 0 21'),
    (16, 41, 'Qxd7+', '1r2k1r1/pbpQnp1p/1b3P2/8/8/B1PB1q2/P4PPP/3R2K1 b - - 0 21'),
    (16, 42, 'Kxd7', '1r4r1/pbpknp1p/1b3P2/8/8/B1PB1q2/P4PPP/3R2K1 w - - 0 22'),
    (16, 43, 'Bf5+', '1r4r1/pbpknp1p/1b3P2/5B2/8/B1P2q2/P4PPP/3R2K1 b - - 1 22'),
    (16, 44, 'Ke8', '1r2k1r1/pbp1np1p/1b3P2/5B2/8/B1P2q2/P4PPP/3R2K1 w - - 2 23'),
    (16, 45, 'Bd7+', '1r2k1r1/pbpBnp1p/1b3P2/8/8/B1P2q2/P4PPP/3R2K1 b - - 3 23'),
    (16, 46, 'Kf8', '1r3kr1/pbpBnp1p/1b3P2/8/8/B1P2q2/P4PPP/3R2K1 w - - 4 24'),
    (16, 47, 'Bxe7#', '1r3kr1/pbpBBp1p/1b3P2/8/8/2P2q2/P4PPP/3R2K1 b - - 0 24');

-- Sinkronkan sequence SERIAL setelah INSERT dengan ID eksplisit
SELECT setval(pg_get_serial_sequence('player',     'player_id'),     (SELECT MAX(player_id)     FROM player));
SELECT setval(pg_get_serial_sequence('tournament', 'tournament_id'), (SELECT MAX(tournament_id) FROM tournament));
SELECT setval(pg_get_serial_sequence('round',      'round_id'),      (SELECT MAX(round_id)      FROM round));
SELECT setval(pg_get_serial_sequence('match',      'match_id'),      (SELECT MAX(match_id)      FROM match));
SELECT setval(pg_get_serial_sequence('move',       'move_id'),       (SELECT MAX(move_id)       FROM move));
