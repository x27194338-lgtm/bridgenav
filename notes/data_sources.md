# Data sources (verified hands-on unless stated)

## USGS St. Louis bridge surveys (verified 2026-12-15)
- 2024 release: "Bathymetry and Velocity Data from Surveys at Highway Bridges Crossing the Missouri
  and Mississippi Rivers near St. Louis, Missouri, May 14-17, 2024", doi:10.5066/P14QYF7K,
  ScienceBase item 69f22b7cb66b010e8bec5be4. Public domain (USGS).
- Mississippi sites: 33 (I-70, Stan Musial Veterans Memorial Br.), 34 (I-55, Poplar Street Br.;
  MacArthur rail bridge ~400 m downstream visible in the survey), 35 (I-255, Jefferson Barracks).
- Content per site: CUBE multibeam bathymetry (X, Y, Z, uncertainty; UTM zone 15N WGS84) and
  depth-averaged velocity on 7 ADCP transects (UTM E/N, distance, east/north components in cm/s,
  magnitude, direction). Site 34: 1,639 velocity points; magnitude up to ~1.8 m/s mid-channel,
  strongly reduced near banks; direction ~195-205 deg (flowing SSW), oblique to the bridge axis.
- Earlier surveys of the same reach: 2020 (doi:10.5066/P9F04JC5), 2016 (doi:10.5066/F71C1VCC;
  USGS SIR 2017-5076) -> multiple discharges available.
- Local copy: data/usgs_stl_2024/ (raw zips in raw/, extracted per site).
