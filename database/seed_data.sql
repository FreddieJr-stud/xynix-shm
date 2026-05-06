-- =============================================================================
-- Smart City Structural Health Monitoring Platform
-- Seed Data for Development and Demo
-- =============================================================================

-- =============================================================================
-- STRUCTURES DATA
-- River wall sections along the Pasig River, Metro Manila
-- =============================================================================

INSERT INTO structures (structure_id, structure_type, zone, name, description, build_year, last_inspection, length_m, material, risk_rating, lat, lon)
VALUES
    -- Zone-A: Newer infrastructure (BGC/Makati section)
    ('PASIG-RW-A001', 'river_wall', 'Zone-A', 'BGC North Wall Section 1', 'Modern concrete river wall with steel reinforcement', 2018, '2025-06-15', 250.0, 'reinforced_concrete', 'LOW', 14.5510, 121.0520),
    ('PASIG-RW-A002', 'river_wall', 'Zone-A', 'BGC North Wall Section 2', 'Modern concrete river wall with steel reinforcement', 2018, '2025-06-15', 280.0, 'reinforced_concrete', 'LOW', 14.5525, 121.0505),
    ('PASIG-RW-A003', 'river_wall', 'Zone-A', 'Makati Riverside Section 1', 'Recent rehabilitation, composite materials', 2020, '2025-08-01', 200.0, 'composite', 'LOW', 14.5540, 121.0490),
    ('PASIG-RW-A004', 'river_wall', 'Zone-A', 'Makati Riverside Section 2', 'Recent rehabilitation, composite materials', 2020, '2025-08-01', 220.0, 'composite', 'LOW', 14.5555, 121.0475),
    ('PASIG-RW-A005', 'river_wall', 'Zone-A', 'BGC South Wall Section 1', 'Modern flood control wall', 2019, '2025-07-10', 300.0, 'reinforced_concrete', 'LOW', 14.5570, 121.0515),
    ('PASIG-RW-A006', 'river_wall', 'Zone-A', 'BGC South Wall Section 2', 'Modern flood control wall', 2019, '2025-07-10', 275.0, 'reinforced_concrete', 'LOW', 14.5585, 121.0500),
    ('PASIG-RW-A007', 'river_wall', 'Zone-A', 'Rockwell Segment A', 'Premium development wall section', 2017, '2025-05-20', 180.0, 'reinforced_concrete', 'LOW', 14.5560, 121.0530),

    -- Zone-B: Mixed age infrastructure (Mandaluyong section)
    ('PASIG-RW-B001', 'river_wall', 'Zone-B', 'Mandaluyong Central Section 1', 'Mid-age concrete wall, some repairs needed', 2008, '2024-11-15', 320.0, 'concrete', 'MEDIUM', 14.5740, 121.0370),
    ('PASIG-RW-B002', 'river_wall', 'Zone-B', 'Mandaluyong Central Section 2', 'Mid-age concrete wall with visible weathering', 2008, '2024-11-15', 290.0, 'concrete', 'MEDIUM', 14.5755, 121.0355),
    ('PASIG-RW-B003', 'river_wall', 'Zone-B', 'Shaw Boulevard Riverbank', 'Rehabilitated section, mixed materials', 2012, '2025-02-20', 250.0, 'mixed', 'MEDIUM', 14.5770, 121.0340),
    ('PASIG-RW-B004', 'river_wall', 'Zone-B', 'Pioneer Segment', 'Industrial area wall, heavy use', 2005, '2024-09-10', 350.0, 'concrete', 'MEDIUM', 14.5785, 121.0380),
    ('PASIG-RW-B005', 'river_wall', 'Zone-B', 'EDSA Crossing Wall', 'High traffic area, frequent monitoring', 2010, '2025-01-05', 200.0, 'reinforced_concrete', 'MEDIUM', 14.5750, 121.0320),

    -- Zone-C: Older infrastructure (Manila/Quiapo section)
    ('PASIG-RW-C001', 'river_wall', 'Zone-C', 'Quiapo Heritage Wall Section 1', 'Historic wall section, original construction', 1975, '2024-06-01', 280.0, 'stone_masonry', 'HIGH', 14.5980, 120.9850),
    ('PASIG-RW-C002', 'river_wall', 'Zone-C', 'Quiapo Heritage Wall Section 2', 'Historic wall section with repairs', 1975, '2024-06-01', 300.0, 'stone_masonry', 'HIGH', 14.5995, 120.9835),
    ('PASIG-RW-C003', 'river_wall', 'Zone-C', 'Sta. Cruz Riverbank', 'Old concrete wall, settlement observed', 1982, '2024-08-15', 350.0, 'concrete', 'HIGH', 14.6010, 120.9820),
    ('PASIG-RW-C004', 'river_wall', 'Zone-C', 'Binondo Canal Wall', 'Colonial era foundation, multiple repairs', 1960, '2024-07-20', 200.0, 'mixed', 'HIGH', 14.6000, 120.9870),
    ('PASIG-RW-C005', 'river_wall', 'Zone-C', 'Jones Bridge Approach', 'Historic bridge approach wall', 1970, '2024-10-01', 150.0, 'stone_concrete', 'HIGH', 14.5975, 120.9780)
ON CONFLICT (structure_id) DO NOTHING;

-- =============================================================================
-- SENSORS DATA
-- IoT devices deployed on structures
-- =============================================================================

-- Zone-A Sensors (20 sensors on newer infrastructure)
INSERT INTO sensors (sensor_id, structure_id, zone, structure_type, name, lat, lon, install_date, last_calibration, firmware_version, status)
VALUES
    ('SHM-RW-A001', 'PASIG-RW-A001', 'Zone-A', 'river_wall', 'BGC-N1-Sensor-01', 14.5512, 121.0522, '2024-01-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A002', 'PASIG-RW-A001', 'Zone-A', 'river_wall', 'BGC-N1-Sensor-02', 14.5508, 121.0518, '2024-01-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A003', 'PASIG-RW-A002', 'Zone-A', 'river_wall', 'BGC-N2-Sensor-01', 14.5527, 121.0507, '2024-01-16', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A004', 'PASIG-RW-A002', 'Zone-A', 'river_wall', 'BGC-N2-Sensor-02', 14.5523, 121.0503, '2024-01-16', '2025-12-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-A005', 'PASIG-RW-A003', 'Zone-A', 'river_wall', 'Makati-R1-Sensor-01', 14.5542, 121.0492, '2024-02-01', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A006', 'PASIG-RW-A003', 'Zone-A', 'river_wall', 'Makati-R1-Sensor-02', 14.5538, 121.0488, '2024-02-01', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A007', 'PASIG-RW-A004', 'Zone-A', 'river_wall', 'Makati-R2-Sensor-01', 14.5557, 121.0477, '2024-02-01', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A008', 'PASIG-RW-A004', 'Zone-A', 'river_wall', 'Makati-R2-Sensor-02', 14.5553, 121.0473, '2024-02-01', '2025-12-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-A009', 'PASIG-RW-A005', 'Zone-A', 'river_wall', 'BGC-S1-Sensor-01', 14.5572, 121.0517, '2024-02-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A010', 'PASIG-RW-A005', 'Zone-A', 'river_wall', 'BGC-S1-Sensor-02', 14.5568, 121.0513, '2024-02-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A011', 'PASIG-RW-A005', 'Zone-A', 'river_wall', 'BGC-S1-Sensor-03', 14.5574, 121.0519, '2024-02-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A012', 'PASIG-RW-A006', 'Zone-A', 'river_wall', 'BGC-S2-Sensor-01', 14.5587, 121.0502, '2024-02-16', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A013', 'PASIG-RW-A006', 'Zone-A', 'river_wall', 'BGC-S2-Sensor-02', 14.5583, 121.0498, '2024-02-16', '2025-12-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-A014', 'PASIG-RW-A006', 'Zone-A', 'river_wall', 'BGC-S2-Sensor-03', 14.5589, 121.0504, '2024-02-16', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A015', 'PASIG-RW-A007', 'Zone-A', 'river_wall', 'Rockwell-A-Sensor-01', 14.5562, 121.0532, '2024-03-01', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A016', 'PASIG-RW-A007', 'Zone-A', 'river_wall', 'Rockwell-A-Sensor-02', 14.5558, 121.0528, '2024-03-01', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A017', 'PASIG-RW-A001', 'Zone-A', 'river_wall', 'BGC-N1-Sensor-03', 14.5514, 121.0524, '2024-03-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A018', 'PASIG-RW-A002', 'Zone-A', 'river_wall', 'BGC-N2-Sensor-03', 14.5529, 121.0509, '2024-03-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A019', 'PASIG-RW-A003', 'Zone-A', 'river_wall', 'Makati-R1-Sensor-03', 14.5544, 121.0494, '2024-03-15', '2025-12-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-A020', 'PASIG-RW-A004', 'Zone-A', 'river_wall', 'Makati-R2-Sensor-03', 14.5559, 121.0479, '2024-03-15', '2025-12-01', '1.3.9', 'ACTIVE'),

    -- Zone-B Sensors (15 sensors on mixed-age infrastructure)
    ('SHM-RW-B001', 'PASIG-RW-B001', 'Zone-B', 'river_wall', 'Manda-C1-Sensor-01', 14.5742, 121.0372, '2023-08-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B002', 'PASIG-RW-B001', 'Zone-B', 'river_wall', 'Manda-C1-Sensor-02', 14.5738, 121.0368, '2023-08-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B003', 'PASIG-RW-B001', 'Zone-B', 'river_wall', 'Manda-C1-Sensor-03', 14.5744, 121.0374, '2023-08-01', '2025-11-15', '1.4.1', 'ACTIVE'),
    ('SHM-RW-B004', 'PASIG-RW-B002', 'Zone-B', 'river_wall', 'Manda-C2-Sensor-01', 14.5757, 121.0357, '2023-08-15', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B005', 'PASIG-RW-B002', 'Zone-B', 'river_wall', 'Manda-C2-Sensor-02', 14.5753, 121.0353, '2023-08-15', '2025-11-15', '1.4.1', 'ACTIVE'),
    ('SHM-RW-B006', 'PASIG-RW-B002', 'Zone-B', 'river_wall', 'Manda-C2-Sensor-03', 14.5759, 121.0359, '2023-08-15', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B007', 'PASIG-RW-B003', 'Zone-B', 'river_wall', 'Shaw-Sensor-01', 14.5772, 121.0342, '2023-09-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B008', 'PASIG-RW-B003', 'Zone-B', 'river_wall', 'Shaw-Sensor-02', 14.5768, 121.0338, '2023-09-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B009', 'PASIG-RW-B003', 'Zone-B', 'river_wall', 'Shaw-Sensor-03', 14.5774, 121.0344, '2023-09-01', '2025-11-15', '1.3.9', 'ACTIVE'),
    ('SHM-RW-B010', 'PASIG-RW-B004', 'Zone-B', 'river_wall', 'Pioneer-Sensor-01', 14.5787, 121.0382, '2023-09-15', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B011', 'PASIG-RW-B004', 'Zone-B', 'river_wall', 'Pioneer-Sensor-02', 14.5783, 121.0378, '2023-09-15', '2025-11-15', '1.4.1', 'ACTIVE'),
    ('SHM-RW-B012', 'PASIG-RW-B004', 'Zone-B', 'river_wall', 'Pioneer-Sensor-03', 14.5789, 121.0384, '2023-09-15', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B013', 'PASIG-RW-B005', 'Zone-B', 'river_wall', 'EDSA-Sensor-01', 14.5752, 121.0322, '2023-10-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B014', 'PASIG-RW-B005', 'Zone-B', 'river_wall', 'EDSA-Sensor-02', 14.5748, 121.0318, '2023-10-01', '2025-11-15', '1.4.2', 'ACTIVE'),
    ('SHM-RW-B015', 'PASIG-RW-B005', 'Zone-B', 'river_wall', 'EDSA-Sensor-03', 14.5754, 121.0324, '2023-10-01', '2025-11-15', '1.3.9', 'ACTIVE'),

    -- Zone-C Sensors (15 sensors on older infrastructure)
    ('SHM-RW-C001', 'PASIG-RW-C001', 'Zone-C', 'river_wall', 'Quiapo-H1-Sensor-01', 14.5982, 120.9852, '2023-05-01', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C002', 'PASIG-RW-C001', 'Zone-C', 'river_wall', 'Quiapo-H1-Sensor-02', 14.5978, 120.9848, '2023-05-01', '2025-10-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-C003', 'PASIG-RW-C001', 'Zone-C', 'river_wall', 'Quiapo-H1-Sensor-03', 14.5984, 120.9854, '2023-05-01', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C004', 'PASIG-RW-C002', 'Zone-C', 'river_wall', 'Quiapo-H2-Sensor-01', 14.5997, 120.9837, '2023-05-15', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C005', 'PASIG-RW-C002', 'Zone-C', 'river_wall', 'Quiapo-H2-Sensor-02', 14.5993, 120.9833, '2023-05-15', '2025-10-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-C006', 'PASIG-RW-C002', 'Zone-C', 'river_wall', 'Quiapo-H2-Sensor-03', 14.5999, 120.9839, '2023-05-15', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C007', 'PASIG-RW-C003', 'Zone-C', 'river_wall', 'StaCruz-Sensor-01', 14.6012, 120.9822, '2023-06-01', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C008', 'PASIG-RW-C003', 'Zone-C', 'river_wall', 'StaCruz-Sensor-02', 14.6008, 120.9818, '2023-06-01', '2025-10-01', '1.3.9', 'ACTIVE'),
    ('SHM-RW-C009', 'PASIG-RW-C003', 'Zone-C', 'river_wall', 'StaCruz-Sensor-03', 14.6014, 120.9824, '2023-06-01', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C010', 'PASIG-RW-C004', 'Zone-C', 'river_wall', 'Binondo-Sensor-01', 14.6002, 120.9872, '2023-06-15', '2025-10-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-C011', 'PASIG-RW-C004', 'Zone-C', 'river_wall', 'Binondo-Sensor-02', 14.5998, 120.9868, '2023-06-15', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C012', 'PASIG-RW-C004', 'Zone-C', 'river_wall', 'Binondo-Sensor-03', 14.6004, 120.9874, '2023-06-15', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C013', 'PASIG-RW-C005', 'Zone-C', 'river_wall', 'Jones-Sensor-01', 14.5977, 120.9782, '2023-07-01', '2025-10-01', '1.4.2', 'ACTIVE'),
    ('SHM-RW-C014', 'PASIG-RW-C005', 'Zone-C', 'river_wall', 'Jones-Sensor-02', 14.5973, 120.9778, '2023-07-01', '2025-10-01', '1.4.1', 'ACTIVE'),
    ('SHM-RW-C015', 'PASIG-RW-C005', 'Zone-C', 'river_wall', 'Jones-Sensor-03', 14.5979, 120.9784, '2023-07-01', '2025-10-01', '1.3.9', 'ACTIVE')
ON CONFLICT (sensor_id) DO NOTHING;

-- =============================================================================
-- Update structure coordinates based on sensor averages
-- =============================================================================
UPDATE structures s
SET
    lat = sensor_avg.avg_lat,
    lon = sensor_avg.avg_lon
FROM (
    SELECT structure_id, AVG(lat) as avg_lat, AVG(lon) as avg_lon
    FROM sensors
    GROUP BY structure_id
) sensor_avg
WHERE s.structure_id = sensor_avg.structure_id;
