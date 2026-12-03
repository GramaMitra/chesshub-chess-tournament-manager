-- =====================================================================
-- ChessHub - Studi Kasus A: Pendaftaran Peserta dan Kuota Turnamen
-- Kelompok 6 | Pembuat: Browo Prawironegoro (01082250038)
-- Prasyarat: jalankan kelompok_06_database.sql lebih dulu (muat ulang berkas itu
--            sebelum tiap skenario uji agar data kembali ke kondisi awal).
-- Tabel terlibat: player, tournament, registration, round, match
-- Objek: pr_register_player, pr_set_registration_status, fn_registration_overview
-- =====================================================================
SET search_path TO kelompok_06, public;

/* pr_register_player
   Tujuan    : Mendaftarkan pemain ke turnamen dengan status awal
               'pending'. Hanya turnamen 'upcoming' menerima
               pendaftaran; pemain yang pernah membatalkan boleh
               mendaftar ulang. Kuota dijaga trigger
               trg_registration_capacity.
   Parameter : p_player_id INT, p_tournament_id INT
   Kembalian : - (PROCEDURE; hasil berupa baris registration
               baru/diperbarui dan RAISE NOTICE)
   Pembuat   : Browo Prawironegoro */
CREATE OR REPLACE PROCEDURE pr_register_player(p_player_id INT, p_tournament_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_t_status VARCHAR(20);
    v_current  VARCHAR(20);
BEGIN
    SELECT tournament_status INTO v_t_status
    FROM tournament WHERE tournament_id = p_tournament_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Turnamen % tidak ditemukan', p_tournament_id;
    END IF;
    IF v_t_status <> 'upcoming' THEN
        RAISE EXCEPTION 'Pendaftaran ditutup: turnamen % berstatus %', p_tournament_id, v_t_status;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM player WHERE player_id = p_player_id) THEN
        RAISE EXCEPTION 'Pemain % tidak ditemukan', p_player_id;
    END IF;

    SELECT registration_status INTO v_current
    FROM registration
    WHERE player_id = p_player_id AND tournament_id = p_tournament_id;

    IF NOT FOUND THEN
        INSERT INTO registration (player_id, tournament_id, registration_status)
        VALUES (p_player_id, p_tournament_id, 'pending');
    ELSIF v_current = 'withdrawn' THEN
        UPDATE registration
        SET registration_status = 'pending', registered_at = CURRENT_TIMESTAMP
        WHERE player_id = p_player_id AND tournament_id = p_tournament_id;
    ELSE
        RAISE EXCEPTION 'Pemain % sudah terdaftar di turnamen % (status: %)',
            p_player_id, p_tournament_id, v_current;
    END IF;

    RAISE NOTICE 'Pemain % terdaftar di turnamen % (status: pending)', p_player_id, p_tournament_id;
END;
$$;

/* pr_set_registration_status
   Tujuan    : Mengonfirmasi (pending -> confirmed, hanya turnamen
               upcoming) atau membatalkan (pending/confirmed ->
               withdrawn) pendaftaran. Pembatalan ditolak bila
               pemain masih punya match yang belum selesai.
   Parameter : p_player_id INT, p_tournament_id INT, p_new_status
               VARCHAR ('confirmed'/'withdrawn')
   Kembalian : - (PROCEDURE; mengubah registration_status dan RAISE
               NOTICE)
   Pembuat   : Browo Prawironegoro */
CREATE OR REPLACE PROCEDURE pr_set_registration_status(
    p_player_id INT, p_tournament_id INT, p_new_status VARCHAR)
LANGUAGE plpgsql AS $$
DECLARE
    v_old      VARCHAR(20);
    v_t_status VARCHAR(20);
BEGIN
    IF p_new_status NOT IN ('confirmed','withdrawn') THEN
        RAISE EXCEPTION 'Status baru harus confirmed atau withdrawn (bukan %)', p_new_status;
    END IF;

    SELECT tournament_status INTO v_t_status
    FROM tournament WHERE tournament_id = p_tournament_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Turnamen % tidak ditemukan', p_tournament_id;
    END IF;
    IF v_t_status IN ('completed','cancelled') THEN
        RAISE EXCEPTION 'Turnamen % sudah %, pendaftaran tidak bisa diubah', p_tournament_id, v_t_status;
    END IF;
    IF p_new_status = 'confirmed' AND v_t_status <> 'upcoming' THEN
        RAISE EXCEPTION 'Konfirmasi hanya untuk turnamen upcoming (turnamen % berstatus %)',
            p_tournament_id, v_t_status;
    END IF;

    SELECT registration_status INTO v_old
    FROM registration
    WHERE player_id = p_player_id AND tournament_id = p_tournament_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Pemain % belum terdaftar di turnamen %', p_player_id, p_tournament_id;
    END IF;
    IF v_old = 'withdrawn' THEN
        RAISE EXCEPTION 'Pendaftaran sudah dibatalkan; daftar ulang lewat pr_register_player';
    END IF;
    IF v_old = p_new_status THEN
        RAISE EXCEPTION 'Status pendaftaran sudah %', v_old;
    END IF;

    IF p_new_status = 'withdrawn' AND EXISTS (
        SELECT 1 FROM match m JOIN round r ON r.round_id = m.round_id
        WHERE r.tournament_id = p_tournament_id
          AND p_player_id IN (m.white_player_id, m.black_player_id)
          AND m.match_status <> 'completed'
    ) THEN
        RAISE EXCEPTION 'Pemain % masih punya match yang belum selesai, tidak bisa mundur', p_player_id;
    END IF;

    UPDATE registration SET registration_status = p_new_status
    WHERE player_id = p_player_id AND tournament_id = p_tournament_id;

    RAISE NOTICE 'Status pemain % di turnamen % berubah: % -> %',
        p_player_id, p_tournament_id, v_old, p_new_status;
END;
$$;

/* fn_registration_overview
   Tujuan    : Daftar pendaftar satu turnamen beserta jumlah match
               selesai tiap pemain, kuota, peserta aktif
               (pending+confirmed), dan sisa kuota.
   Parameter : p_tournament_id INT
   Kembalian : TABLE(urutan, username, full_name, fide_rating,
               registration_status, registered_at, match_selesai,
               kuota, peserta_aktif, sisa_kuota)
   Pembuat   : Browo Prawironegoro */
CREATE OR REPLACE FUNCTION fn_registration_overview(p_tournament_id INT)
RETURNS TABLE (
    urutan              BIGINT,
    username            VARCHAR,
    full_name           VARCHAR,
    fide_rating         INT,
    registration_status VARCHAR,
    registered_at       TIMESTAMP,
    match_selesai       BIGINT,
    kuota               INT,
    peserta_aktif       BIGINT,
    sisa_kuota          BIGINT
)
LANGUAGE plpgsql AS $$
#variable_conflict use_column
DECLARE
    v_max    INT;
    v_active BIGINT;
BEGIN
    SELECT t.max_participants INTO v_max
    FROM tournament t WHERE t.tournament_id = p_tournament_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Turnamen % tidak ditemukan', p_tournament_id;
    END IF;

    SELECT COUNT(*) INTO v_active
    FROM registration g
    WHERE g.tournament_id = p_tournament_id
      AND g.registration_status IN ('pending','confirmed');

    RETURN QUERY
    SELECT ROW_NUMBER() OVER (ORDER BY g.registered_at, p.username),
           p.username, p.full_name, p.fide_rating,
           g.registration_status, g.registered_at,
           (SELECT COUNT(*)
              FROM match m JOIN round r ON r.round_id = m.round_id
             WHERE r.tournament_id = g.tournament_id
               AND m.match_status = 'completed'
               AND p.player_id IN (m.white_player_id, m.black_player_id)),
           v_max, v_active,
           CASE WHEN v_max IS NULL THEN NULL ELSE v_max - v_active END
    FROM registration g
    JOIN player p ON p.player_id = g.player_id
    WHERE g.tournament_id = p_tournament_id
    ORDER BY g.registered_at, p.username;
END;
$$;

/* =====================================================================
   SKENARIO UJI (jalankan di psql setelah berkas ini; hapus tanda komentar ini)
   ===================================================================== */
/*
\set ON_ERROR_STOP off
\set VERBOSITY terse
\pset pager off
\pset null '-'
SET search_path TO kelompok_06, public;

\echo '=== A1 (NORMAL): pendaftaran sampai kuota penuh, lalu slot kosong terpakai ==='
\echo 'Kondisi awal Open Catur Januari (turnamen 3, kuota 8):'
SELECT urutan, username, registration_status, peserta_aktif, kuota, sisa_kuota FROM fn_registration_overview(3);
CALL pr_register_player(20, 3);
CALL pr_set_registration_status(6, 3, 'confirmed');
CALL pr_register_player(16, 3);
\echo '-- kuota 8 terpenuhi, pemain ke-9 mendaftar:'
CALL pr_register_player(21, 3);
\echo '-- lina_a (12) mundur, slot kosong, tito_b (21) mendaftar lagi:'
CALL pr_set_registration_status(12, 3, 'withdrawn');
CALL pr_register_player(21, 3);
SELECT urutan, username, registration_status, peserta_aktif, kuota, sisa_kuota FROM fn_registration_overview(3);

\echo
\echo '=== A2 (KHUSUS): pendaftaran/pembatalan yang melanggar aturan ==='
\echo '-- daftar ke turnamen yang sudah berjalan (2):'
CALL pr_register_player(20, 2);
\echo '-- andi_k (1) mundur dari turnamen 2 padahal match 33 belum selesai:'
CALL pr_set_registration_status(1, 2, 'withdrawn');
\echo '-- pemain tidak ada, daftar dua kali, turnamen selesai, status tidak valid:'
CALL pr_register_player(999, 3);
CALL pr_register_player(1, 3);
CALL pr_set_registration_status(1, 1, 'withdrawn');
CALL pr_set_registration_status(1, 3, 'pending');
\echo '-- kondisi turnamen 2 tidak berubah (andi_k tetap confirmed):'
SELECT username, registration_status, match_selesai FROM fn_registration_overview(2) WHERE username IN ('andi_k','eko_p') ORDER BY username;
*/
