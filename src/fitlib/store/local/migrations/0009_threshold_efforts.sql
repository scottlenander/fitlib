-- Each ride's best 30-, 45- and 60-minute power efforts with the heart rate through them, for
-- threshold heart rate. FTP-independent, like ride_curves; filled for older rides by
-- recompute (METRICS_VERSION 7).
CREATE TABLE ride_threshold_efforts (
    ride_id    TEXT    NOT NULL REFERENCES rides (id) ON DELETE CASCADE,
    duration_s INTEGER NOT NULL,
    avg_power  REAL    NOT NULL,
    np         REAL    NOT NULL,
    hr         REAL    NOT NULL,
    PRIMARY KEY (ride_id, duration_s)
) WITHOUT ROWID;
