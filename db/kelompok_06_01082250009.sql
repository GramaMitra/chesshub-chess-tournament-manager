-- =====================================================================
-- ChessHub - Studi Kasus C: Klasemen Turnamen dan Statistik Pemain
-- Kelompok 6 | Pembuat: Mark Benjamin Aldric Elisa Laloh (01082250009)
-- Prasyarat: jalankan kelompok_06_database.sql lebih dulu (muat ulang berkas itu
--            sebelum tiap skenario uji agar data kembali ke kondisi awal).
-- Tabel terlibat: tournament, registration, player, round, match, bye
-- Objek: v_player_results, fn_standings, fn_player_stats, fn_player_history
-- Klasemen dan statistik diturunkan dari data (tidak disimpan) sehingga
-- selalu konsisten dengan hasil match terbaru.
-- =====================================================================
SET search_path TO kelompok_06, public;

/* v_player_results
   Tujuan    : Satu baris per pemain per match selesai (sudut
               pandang pemain): warna, skor 1/0.5/0, dan hasil
               W/D/L. Dasar semua perhitungan klasemen dan
               statistik.
   Parameter : -
   Kembalian : VIEW(tournament_id, round_id, match_id, player_id,
               opponent_id, color, score, outcome)
   Pembuat   : Mark Benjamin Aldric Elisa Laloh */
CREATE OR REPLACE VIEW v_player_results AS
SELECT r.tournament_id, m.round_id, m.match_id,
       m.white_player_id AS player_id,
       m.black_player_id AS opponent_id,
       'white'::TEXT     AS color,
       CASE m.result WHEN '1-0' THEN 1.0 WHEN '1/2-1/2' THEN 0.5 ELSE 0.0 END AS score,
       CASE m.result WHEN '1-0' THEN 'W'  WHEN '1/2-1/2' THEN 'D' ELSE 'L'  END AS outcome
FROM match m JOIN round r ON r.round_id = m.round_id
WHERE m.match_status = 'completed'
UNION ALL
SELECT r.tournament_id, m.round_id, m.match_id,
       m.black_player_id,
       m.white_player_id,
       'black'::TEXT,
       CASE m.result WHEN '0-1' THEN 1.0 WHEN '1/2-1/2' THEN 0.5 ELSE 0.0 END,
       CASE m.result WHEN '0-1' THEN 'W'  WHEN '1/2-1/2' THEN 'D' ELSE 'L'  END
FROM match m JOIN round r ON r.round_id = m.round_id
WHERE m.match_status = 'completed';

/* fn_standings
   Tujuan    : Klasemen satu turnamen: poin match + poin bye,
               peserta confirmed. Poin sama berperingkat sama
               (RANK). Urut peringkat lalu username.
   Parameter : p_tournament_id INT
   Kembalian : TABLE(peringkat, player_id, username, main, menang,
               seri, kalah, poin_match, poin_bye, poin)
   Pembuat   : Mark Benjamin Aldric Elisa Laloh */
CREATE OR REPLACE FUNCTION fn_standings(p_tournament_id INT)
RETURNS TABLE (
    peringkat  BIGINT,
    player_id  INT,
    username   VARCHAR,
    main       BIGINT,
    menang     BIGINT,
    seri       BIGINT,
    kalah      BIGINT,
    poin_match NUMERIC,
    poin_bye   NUMERIC,
    poin       NUMERIC
)
LANGUAGE plpgsql AS $$
#variable_conflict use_column
BEGIN
    IF NOT EXISTS (SELECT 1 FROM tournament t WHERE t.tournament_id = p_tournament_id) THEN
        RAISE EXCEPTION 'Turnamen % tidak ditemukan', p_tournament_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM v_player_results v WHERE v.tournament_id = p_tournament_id) THEN
        RAISE NOTICE 'Turnamen % belum punya match selesai; semua poin 0', p_tournament_id;
    END IF;

    RETURN QUERY
    SELECT s.*
    FROM (
        SELECT RANK() OVER (ORDER BY a.poin_match + a.poin_bye DESC)::BIGINT AS peringkat,
               a.player_id, a.username, a.main, a.menang, a.seri, a.kalah,
               a.poin_match, a.poin_bye, a.poin_match + a.poin_bye AS poin
        FROM (
            SELECT g.player_id, p.username,
                   COUNT(v.match_id)                       AS main,
                   COUNT(*) FILTER (WHERE v.outcome = 'W') AS menang,
                   COUNT(*) FILTER (WHERE v.outcome = 'D') AS seri,
                   COUNT(*) FILTER (WHERE v.outcome = 'L') AS kalah,
                   COALESCE(SUM(v.score), 0)::NUMERIC      AS poin_match,
                   COALESCE((SELECT SUM(b.points_awarded)
                               FROM bye b JOIN round rd ON rd.round_id = b.round_id
                              WHERE rd.tournament_id = g.tournament_id
                                AND b.player_id      = g.player_id), 0)::NUMERIC AS poin_bye
            FROM registration g
            JOIN player p ON p.player_id = g.player_id
            LEFT JOIN v_player_results v
                   ON v.tournament_id = g.tournament_id AND v.player_id = g.player_id
            WHERE g.tournament_id = p_tournament_id
              AND g.registration_status = 'confirmed'
            GROUP BY g.tournament_id, g.player_id, p.username
        ) a
    ) s
    ORDER BY s.peringkat, s.username;
END;
$$;

/* fn_player_stats
   Tujuan    : Statistik lintas turnamen: rekor menang/seri/kalah,
               persentase menang, rekor sebagai putih/hitam, dan
               performa dibanding rating (poin aktual vs poin
               harapan rumus Elo terhadap rating lawan).
   Parameter : p_player_id INT
   Kembalian : TABLE satu baris (username, fide_rating,
               turnamen_diikuti, main, menang, seri, kalah,
               menang_persen, main_putih, menang_putih, main_hitam,
               menang_hitam, poin_aktual, poin_harapan,
               selisih_performa)
   Pembuat   : Mark Benjamin Aldric Elisa Laloh */
CREATE OR REPLACE FUNCTION fn_player_stats(p_player_id INT)
RETURNS TABLE (
    username         VARCHAR,
    fide_rating      INT,
    turnamen_diikuti BIGINT,
    main             BIGINT,
    menang           BIGINT,
    seri             BIGINT,
    kalah            BIGINT,
    menang_persen    NUMERIC,
    main_putih       BIGINT,
    menang_putih     BIGINT,
    main_hitam       BIGINT,
    menang_hitam     BIGINT,
    poin_aktual      NUMERIC,
    poin_harapan     NUMERIC,
    selisih_performa NUMERIC
)
LANGUAGE plpgsql AS $$
#variable_conflict use_column
BEGIN
    IF NOT EXISTS (SELECT 1 FROM player p WHERE p.player_id = p_player_id) THEN
        RAISE EXCEPTION 'Pemain % tidak ditemukan', p_player_id;
    END IF;

    RETURN QUERY
    SELECT p.username, p.fide_rating,
           (SELECT COUNT(*) FROM registration g
             WHERE g.player_id = p.player_id AND g.registration_status = 'confirmed'),
           COUNT(v.match_id),
           COUNT(*) FILTER (WHERE v.outcome = 'W'),
           COUNT(*) FILTER (WHERE v.outcome = 'D'),
           COUNT(*) FILTER (WHERE v.outcome = 'L'),
           ROUND(100.0 * COUNT(*) FILTER (WHERE v.outcome = 'W') / NULLIF(COUNT(v.match_id), 0), 1),
           COUNT(*) FILTER (WHERE v.color = 'white'),
           COUNT(*) FILTER (WHERE v.color = 'white' AND v.outcome = 'W'),
           COUNT(*) FILTER (WHERE v.color = 'black'),
           COUNT(*) FILTER (WHERE v.color = 'black' AND v.outcome = 'W'),
           COALESCE(SUM(v.score), 0)::NUMERIC,
           ROUND(COALESCE(SUM(1.0 / (1.0 + POWER(10.0,
                 (o.fide_rating - p.fide_rating) / 400.0))), 0), 2)::NUMERIC,
           ROUND(COALESCE(SUM(v.score), 0)
                 - COALESCE(SUM(1.0 / (1.0 + POWER(10.0,
                 (o.fide_rating - p.fide_rating) / 400.0))), 0), 2)::NUMERIC
    FROM player p
    LEFT JOIN v_player_results v ON v.player_id = p.player_id
    LEFT JOIN player o           ON o.player_id = v.opponent_id
    WHERE p.player_id = p_player_id
    GROUP BY p.player_id, p.username, p.fide_rating;
END;
$$;

/* fn_player_history
   Tujuan    : Riwayat turnamen seorang pemain (turnamen
               berjalan/selesai): peringkat, poin, dan jumlah
               partai, memakai fn_standings.
   Parameter : p_player_id INT
   Kembalian : TABLE(tournament_id, tournament_name,
               tournament_status, peringkat, peserta, main, poin)
   Pembuat   : Mark Benjamin Aldric Elisa Laloh */
CREATE OR REPLACE FUNCTION fn_player_history(p_player_id INT)
RETURNS TABLE (
    tournament_id     INT,
    tournament_name   VARCHAR,
    tournament_status VARCHAR,
    peringkat         BIGINT,
    peserta           BIGINT,
    main              BIGINT,
    poin              NUMERIC
)
LANGUAGE plpgsql AS $$
#variable_conflict use_column
BEGIN
    IF NOT EXISTS (SELECT 1 FROM player p WHERE p.player_id = p_player_id) THEN
        RAISE EXCEPTION 'Pemain % tidak ditemukan', p_player_id;
    END IF;

    RETURN QUERY
    SELECT t.tournament_id, t.tournament_name, t.tournament_status,
           s.peringkat,
           (SELECT COUNT(*) FROM registration x
             WHERE x.tournament_id = t.tournament_id AND x.registration_status = 'confirmed'),
           s.main, s.poin
    FROM registration g
    JOIN tournament t ON t.tournament_id = g.tournament_id
    CROSS JOIN LATERAL fn_standings(t.tournament_id) s
    WHERE g.player_id = p_player_id
      AND g.registration_status = 'confirmed'
      AND t.tournament_status IN ('ongoing','completed')
      AND s.player_id = p_player_id
    ORDER BY t.start_date;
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

\echo '=== C1 (NORMAL): klasemen dan statistik ==='
\echo '-- Klasemen akhir Turnamen Catur Kampus 2026 (turnamen 1):'
SELECT * FROM fn_standings(1);
\echo '-- Klasemen sementara Rapid Cup Desember (turnamen 2, 2 match ronde 2 belum selesai):'
SELECT * FROM fn_standings(2);
\echo '-- Statistik andi_k (1) dan riwayat turnamennya:'
\x on
SELECT * FROM fn_player_stats(1);
\x off
SELECT * FROM fn_player_history(1);

\echo
\echo '=== C2 (KHUSUS): data kosong dan masukan salah ==='
\echo '-- turnamen belum punya match selesai (3): semua poin 0, peringkat sama'
SELECT * FROM fn_standings(3);
\echo '-- pemain terdaftar tetapi belum pernah bermain (24):'
\x on
SELECT * FROM fn_player_stats(24);
\x off
SELECT * FROM fn_player_history(24);
\echo '-- turnamen / pemain tidak ada:'
SELECT * FROM fn_standings(99);
SELECT * FROM fn_player_stats(999);
*/
