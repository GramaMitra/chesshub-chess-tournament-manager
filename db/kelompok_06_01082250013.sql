-- =====================================================================
-- ChessHub - Studi Kasus B: Pairing Ronde Swiss dan Pencatatan Hasil
-- Kelompok 6 | Pembuat: Grama Quamatra Rahardian Baskara Mitra (01082250013)
-- Prasyarat: jalankan kelompok_06_database.sql lebih dulu (muat ulang berkas itu
--            sebelum tiap skenario uji agar data kembali ke kondisi awal).
-- Tabel terlibat: tournament, registration, round, match, bye, player
-- Objek: pr_save_round_pairings, pr_record_match_result, fn_round_summary
-- Catatan: pasangan dihitung di aplikasi (Python); database menyimpannya
--          secara atomik dan menjaga seluruh aturan bisnis.
-- =====================================================================
SET search_path TO kelompok_06, public;

/* pr_save_round_pairings
   Tujuan    : Menyimpan seluruh pasangan satu ronde (match + bye)
               secara atomik lalu membuka ronde. Semua berhasil atau
               semuanya dibatalkan (rollback).
   Parameter : p_round_id INT; p_pairs JSONB, contoh
               [{"white":1,"black":4}]; p_bye_player_id INT DEFAULT
               NULL (wajib jika peserta confirmed ganjil)
   Kembalian : - (PROCEDURE; menambah baris match dan bye, mengubah
               status round/tournament, RAISE NOTICE)
   Pembuat   : Grama Quamatra Rahardian Baskara Mitra */
CREATE OR REPLACE PROCEDURE pr_save_round_pairings(
    p_round_id INT, p_pairs JSONB, p_bye_player_id INT DEFAULT NULL)
LANGUAGE plpgsql AS $$
DECLARE
    v_tournament_id INT;
    v_round_number  INT;
    v_round_status  VARCHAR(20);
    v_confirmed     INT;
    v_paired        INT := 0;
    v_pair          JSONB;
BEGIN
    SELECT tournament_id, round_number, round_status
      INTO v_tournament_id, v_round_number, v_round_status
    FROM round WHERE round_id = p_round_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ronde % tidak ditemukan', p_round_id;
    END IF;
    IF v_round_status <> 'pending' THEN
        RAISE EXCEPTION 'Ronde % sudah berstatus %, pairing hanya untuk ronde pending',
            p_round_id, v_round_status;
    END IF;
    IF v_round_number > 1 AND NOT EXISTS (
        SELECT 1 FROM round
        WHERE tournament_id = v_tournament_id
          AND round_number  = v_round_number - 1
          AND round_status  = 'completed'
    ) THEN
        RAISE EXCEPTION 'Ronde % belum bisa dipasangkan: ronde sebelumnya belum selesai', v_round_number;
    END IF;
    IF p_pairs IS NULL OR jsonb_typeof(p_pairs) <> 'array' THEN
        RAISE EXCEPTION 'p_pairs harus berupa JSON array';
    END IF;

    SELECT COUNT(*) INTO v_confirmed
    FROM registration
    WHERE tournament_id = v_tournament_id AND registration_status = 'confirmed';

    IF v_confirmed % 2 = 1 AND p_bye_player_id IS NULL THEN
        RAISE EXCEPTION 'Peserta confirmed berjumlah ganjil (%), pemain bye wajib ditentukan', v_confirmed;
    END IF;
    IF v_confirmed % 2 = 0 AND p_bye_player_id IS NOT NULL THEN
        RAISE EXCEPTION 'Peserta confirmed berjumlah genap (%), tidak boleh ada bye', v_confirmed;
    END IF;
    IF p_bye_player_id IS NOT NULL AND EXISTS (
        SELECT 1 FROM bye b JOIN round r ON r.round_id = b.round_id
        WHERE r.tournament_id = v_tournament_id AND b.player_id = p_bye_player_id
    ) THEN
        RAISE EXCEPTION 'Pemain % sudah pernah mendapat bye di turnamen ini', p_bye_player_id;
    END IF;

    -- Trigger memvalidasi tiap match: pemain confirmed, tidak ganda dalam ronde
    FOR v_pair IN SELECT * FROM jsonb_array_elements(p_pairs) LOOP
        INSERT INTO match (round_id, white_player_id, black_player_id, match_status)
        VALUES (p_round_id, (v_pair->>'white')::INT, (v_pair->>'black')::INT, 'scheduled');
        v_paired := v_paired + 2;
    END LOOP;

    IF p_bye_player_id IS NOT NULL THEN
        INSERT INTO bye (round_id, player_id, points_awarded) VALUES (p_round_id, p_bye_player_id, 1.0);
        v_paired := v_paired + 1;
    END IF;

    IF v_paired <> v_confirmed THEN
        RAISE EXCEPTION 'Pairing tidak lengkap: % pemain terpasang, seharusnya % (semua peserta confirmed)',
            v_paired, v_confirmed;
    END IF;

    UPDATE round SET round_status = 'ongoing' WHERE round_id = p_round_id;
    UPDATE tournament SET tournament_status = 'ongoing'
    WHERE tournament_id = v_tournament_id AND tournament_status = 'upcoming';

    RAISE NOTICE 'Ronde % (turnamen %) dibuka: % pemain terpasang', v_round_number, v_tournament_id, v_paired;
END;
$$;

/* pr_record_match_result
   Tujuan    : Mencatat hasil match. Bila semua match ronde selesai,
               ronde ditutup; bila itu ronde terakhir, turnamen ikut
               ditutup. Baris round dikunci lebih dulu agar dua
               match terakhir yang selesai bersamaan tetap menutup
               ronde dengan benar.
   Parameter : p_match_id INT, p_result VARCHAR
               ('1-0'/'0-1'/'1/2-1/2'), p_pgn TEXT DEFAULT NULL
   Kembalian : - (PROCEDURE; mengubah match, round, tournament,
               RAISE NOTICE)
   Pembuat   : Grama Quamatra Rahardian Baskara Mitra */
CREATE OR REPLACE PROCEDURE pr_record_match_result(
    p_match_id INT, p_result VARCHAR, p_pgn TEXT DEFAULT NULL)
LANGUAGE plpgsql AS $$
DECLARE
    v_round_id      INT;
    v_status        VARCHAR(20);
    v_tournament_id INT;
    v_round_number  INT;
    v_total_rounds  INT;
BEGIN
    SELECT round_id INTO v_round_id FROM match WHERE match_id = p_match_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Match % tidak ditemukan', p_match_id;
    END IF;
    IF p_result IS NULL OR p_result NOT IN ('1-0','0-1','1/2-1/2') THEN
        RAISE EXCEPTION 'Hasil harus 1-0, 0-1, atau 1/2-1/2 (bukan %)', p_result;
    END IF;

    SELECT tournament_id, round_number INTO v_tournament_id, v_round_number
    FROM round WHERE round_id = v_round_id FOR UPDATE;

    SELECT match_status INTO v_status FROM match WHERE match_id = p_match_id FOR UPDATE;
    IF v_status = 'completed' THEN
        RAISE EXCEPTION 'Match % sudah selesai', p_match_id;
    END IF;

    UPDATE match
    SET result = p_result, match_status = 'completed', pgn_text = COALESCE(p_pgn, pgn_text)
    WHERE match_id = p_match_id;

    IF NOT EXISTS (SELECT 1 FROM match WHERE round_id = v_round_id AND match_status <> 'completed') THEN
        UPDATE round SET round_status = 'completed' WHERE round_id = v_round_id;
        RAISE NOTICE 'Semua match ronde % selesai: ronde ditutup', v_round_number;

        SELECT total_rounds INTO v_total_rounds FROM tournament WHERE tournament_id = v_tournament_id;
        IF v_total_rounds IS NOT NULL AND v_round_number = v_total_rounds THEN
            UPDATE tournament SET tournament_status = 'completed' WHERE tournament_id = v_tournament_id;
            RAISE NOTICE 'Ronde terakhir selesai: turnamen % ditutup', v_tournament_id;
        END IF;
    END IF;
END;
$$;

/* fn_round_summary
   Tujuan    : Ringkasan satu ronde: tiap match (putih, hitam,
               status, hasil) dan pemain bye pada baris terakhir
               (nomor NULL).
   Parameter : p_round_id INT
   Kembalian : TABLE(nomor, jenis, putih, hitam, status, hasil)
   Pembuat   : Grama Quamatra Rahardian Baskara Mitra */
CREATE OR REPLACE FUNCTION fn_round_summary(p_round_id INT)
RETURNS TABLE (
    nomor  INT,
    jenis  TEXT,
    putih  VARCHAR,
    hitam  VARCHAR,
    status VARCHAR,
    hasil  TEXT
)
LANGUAGE plpgsql AS $$
#variable_conflict use_column
BEGIN
    IF NOT EXISTS (SELECT 1 FROM round r WHERE r.round_id = p_round_id) THEN
        RAISE EXCEPTION 'Ronde % tidak ditemukan', p_round_id;
    END IF;

    RETURN QUERY
    SELECT x.nomor, x.jenis, x.putih, x.hitam, x.status, x.hasil
    FROM (
        SELECT m.match_id AS nomor, 'match'::TEXT AS jenis,
               w.username AS putih, b.username AS hitam,
               m.match_status AS status, COALESCE(m.result, '-')::TEXT AS hasil,
               0 AS urut
        FROM match m
        JOIN player w ON w.player_id = m.white_player_id
        JOIN player b ON b.player_id = m.black_player_id
        WHERE m.round_id = p_round_id
        UNION ALL
        SELECT NULL::INT, 'bye'::TEXT, p.username, NULL::VARCHAR,
               'bye'::VARCHAR, ('+' || y.points_awarded)::TEXT, 1
        FROM bye y JOIN player p ON p.player_id = y.player_id
        WHERE y.round_id = p_round_id
    ) x
    ORDER BY x.urut, x.nomor;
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

\echo '=== B1 (NORMAL): selesaikan ronde 2, buat ronde 3, pairing atomik ==='
\echo 'Kondisi ronde 2 Rapid Cup (round_id 7): dua match belum selesai'
SELECT * FROM fn_round_summary(7);
CALL pr_record_match_result(32, '1-0');
CALL pr_record_match_result(33, '1/2-1/2');
SELECT round_number, round_status FROM round WHERE tournament_id = 2 ORDER BY round_number;
INSERT INTO round (tournament_id, round_number) VALUES (2, 3) RETURNING round_id \gset
\echo '-- pairing SALAH: eko_p (5) sudah withdrawn -> ditolak, match pertama ikut dibatalkan'
CALL pr_save_round_pairings(:round_id, '[{"white":13,"black":3},{"white":7,"black":5},{"white":2,"black":19},{"white":14,"black":1}]', 11);
SELECT (SELECT COUNT(*) FROM match WHERE round_id = :round_id) AS match_tersimpan,
       (SELECT round_status FROM round WHERE round_id = :round_id) AS status_ronde;
\echo '-- pairing TIDAK LENGKAP (hanya 3 match) -> ditolak'
CALL pr_save_round_pairings(:round_id, '[{"white":13,"black":3},{"white":7,"black":8},{"white":2,"black":19}]', 11);
\echo '-- pairing BENAR (hasil algoritma Swiss di Python), bye: kevin_t (11)'
CALL pr_save_round_pairings(:round_id, '[{"white":13,"black":3},{"white":7,"black":8},{"white":2,"black":19},{"white":14,"black":1}]', 11);
SELECT * FROM fn_round_summary(:round_id);
SELECT round_number, round_status FROM round WHERE tournament_id = 2 ORDER BY round_number;

\echo
\echo '=== B2 (KHUSUS): aturan yang harus menolak ==='
\echo '-- pairing diulang pada ronde yang sudah berjalan:'
CALL pr_save_round_pairings(:round_id, '[{"white":13,"black":3},{"white":7,"black":8},{"white":2,"black":19},{"white":14,"black":1}]', 11);
INSERT INTO round (tournament_id, round_number) VALUES (2, 4) RETURNING round_id AS round4 \gset
\echo '-- ronde 4 dipasangkan padahal ronde 3 belum selesai:'
CALL pr_save_round_pairings(:round4, '[{"white":1,"black":3}]', 11);
\echo '-- hasil tidak valid, match tidak ada, match sudah selesai:'
CALL pr_record_match_result(32, '1-0');
CALL pr_record_match_result(9999, '1-0');
SELECT match_id AS m_new FROM match WHERE round_id = :round_id ORDER BY match_id LIMIT 1 \gset
CALL pr_record_match_result(:m_new, '2-0');
\echo '-- ronde 5 melebihi total_rounds=4 (trigger):'
INSERT INTO round (tournament_id, round_number) VALUES (2, 5);
\echo '-- selesaikan 4 match ronde 3 -> ronde ditutup otomatis:'
SELECT (array_agg(match_id ORDER BY match_id))[1] AS m1, (array_agg(match_id ORDER BY match_id))[2] AS m2,
       (array_agg(match_id ORDER BY match_id))[3] AS m3, (array_agg(match_id ORDER BY match_id))[4] AS m4
FROM match WHERE round_id = :round_id \gset
CALL pr_record_match_result(:m1, '1-0');
CALL pr_record_match_result(:m2, '0-1');
CALL pr_record_match_result(:m3, '1/2-1/2');
CALL pr_record_match_result(:m4, '1-0');
SELECT round_number, round_status FROM round WHERE tournament_id = 2 ORDER BY round_number;
SELECT * FROM fn_round_summary(:round_id);
*/
