Attributes {
    HDF5_ROOT_GROUP {
        HDFEOS%20INFORMATION {
            String Dataset "StructMetadata.0";
        }
        HDFEOS {
            ADDITIONAL {
                FILE_ATTRIBUTES {
                }
            }
            GRIDS {
                VIIRS_Grid_DNB_2d {
                    Data%20Fields {
                        String Dataset "lon", "DNB_BRDF-Corrected_NTL", "Mandatory_Quality_Flag", "Latest_High_Quality_Retrieval", "lat", "Gap_Filled_DNB_BRDF-Corrected_NTL", "QF_Cloud_Mask", "Snow_Flag", "DNB_Lunar_Irradiance";
                    }
                }
            }
        }
    }
    H5_GLOBAL {
        String HDF5_OBJ_FULLPATH "H5_GLOBAL";
        String identifier_product_doi "10.5067/VIIRS/VNP46A2.002";
        String RangeEndingDate "2024-09-28";
        String VerticalTileNumber "05";
        String DataResolution "15 arc-second";
        String creator_url "https://ladsweb.modaps.eosdis.nasa.gov";
        String SensorShortname "VIIRS";
        String EndTime "2024-09-28 23:59:59.000";
        String TileID "61021005";
        Float32 NorthBoundingCoord 40.;
        String SatelliteInstrument "NPP_OPS";
        String creator_name "VIIRS Land SIPS Processing Group";
        String GranuleDayNightFlag "Night";
        String publisher_name "LAADS";
        String LongName "VIIRS/NPP Gap-Filled Lunar BRDF-Adjusted Nighttime Lights Daily L3 Global 15 arc-second Linear Lat Lon Grid";
        String naming_authority "gov.nasa.gsfc.VIIRSland";
        String InputPointer "VNPLG09GA.A2024272.h21v05.002.2024275200102.h5,VNPLG43DNBA1.A2024272.h21v05.002.2024280110238.h5,MCD12Q1.A2013001.Global.005.T1.Geo.h21v05.bin,MCD12Q1.A2013001.Global.005.T3.Geo.h21v05.bin,VNP46A1.A2024272.h21v05.002.2024338152341.h5,VNP04LGA.A2024272.h21v05.002.2025043033754.hdf,MODLG44W.A2012001.h21v05.006.2020176000000.bin,VNP46A2_DB.A2024269.h21v05.002.2025043013753.hdf";
        String PGEVersion "2.0.5";
        String creator_email "modis-ops@lists.nasa.gov";
        String VersionID "002";
        Float32 SouthBoundingCoord 30.;
        String RangeEndingTime "23:59:59.000";
        String identifier_product_doi_authority "https://doi.org";
        String comment "For additional information regarding traceability for reference-based sensor calibration, VIIRS Level-1B measurement uncertainty, and radiometric accuracy, refer to the following DOIs: identifier_product_doi = 10.5067/VIIRS/VNP02IMG.002; 10.5067/VIIRS/VNP02MOD.002; 10.5067/VIIRS/VNP02DNB.002; For additional information regarding geometric correction methods and reference data sources, and geometric accuracy of the L1 data, refer to the following DOI: identifier_product_doi = 10.5067/VIIRS/VNP03IMG.002; 10.5067/VIIRS/VNP03MOD.002; 10.5067/VIIRS/VNP03DNB.002";
        String ProcessingCenter "LandSIPS";
        String Conventions "CF-1.6";
        String ProcessingEnvironment "Linux minion20365 5.4.0-1109-fips #119-Ubuntu SMP Wed Oct 16 13:54:59 UTC 2024 x86_64 x86_64 x86_64 GNU/Linux";
        String HorizontalTileNumber "21";
        String PGE_Name "PGE555";
        Float32 EastBoundingCoord 40.;
        String PGE_EndTime "2024-09-28 23:59:59.000";
        String ShortName "VNP46A2";
        String StartTime "2024-09-28 00:00:00.000";
        String DayNightFlag "Night";
        String RangeBeginningTime "00:00:00.000";
        String publisher_url "https://ladsweb.modaps.eosdis.nasa.gov";
        Float64 GRingPointLongitude 30., 30., 40., 40.;
        String PGENumber "555";
        String RangeBeginningDate "2024-09-28";
        String PlatformShortName "SUOMI-NPP";
        String PGE_StartTime "2024-09-28 00:00:00.000";
        Float64 GRingPointLatitude 30., 40., 40., 30.;
        Int32 GRingPointSequenceNo 1, 2, 3, 4;
        String AlgorithmVersion "NPP_PR46A2 1.0.3";
        String publisher_email "modis-ops@lists.nasa.gov";
        String LocalGranuleID "VNP46A2.A2024272.h21v05.002.2025043033854.h5";
        String AlgorithmType "SCI";
        Float32 WestBoundingCoord 30.;
        String ProductionTime "2025-02-12 03:38:54.000";
    }
    /HDFEOS%20INFORMATION/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS INFORMATION/";
        String HDFEOSVersion "HDFEOS_5.1.16";
    }
    /HDFEOS%20INFORMATION/StructMetadata.0 {
        String HDF5_OBJ_FULLPATH "/HDFEOS INFORMATION/StructMetadata.0";
    }
    /HDFEOS/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/";
    }
    /HDFEOS/ADDITIONAL/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/ADDITIONAL/";
    }
    /HDFEOS/ADDITIONAL/FILE_ATTRIBUTES/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/ADDITIONAL/FILE_ATTRIBUTES/";
    }
    /HDFEOS/GRIDS/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/ {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/lon {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/lon";
        String long_name "longitude";
        String units "degrees_east";
        String _CoordinateAxisType "Lon";
        String _FillValue "-999.9";
        String valid_min "-180.0";
        String valid_max "180.0";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/DNB_BRDF-Corrected_NTL {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/DNB_BRDF-Corrected_NTL";
        Float32 _FillValue -999.9000244;
        String long_name "BRDF Corrected DNB Radiance";
        String units "nWatts/(cm^2 sr) 
";
        String valid_range ">=0.0 
";
        Float64 scale_factor 1.;
        Float64 offset 0.;
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/Mandatory_Quality_Flag {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/Mandatory_Quality_Flag";
        Byte _FillValue 255;
        String units "Flag, no units 
";
        String long_name "Mandatory Quality Flag of BRDF Corrected DNB Radiance";
        String valid_range "0 - 5 
";
        String Description "00	High-Quality	Main Algorithm 
01	Poor-Quality	Main Algorithm (Outlier, Potential cloud contamination or other issues)
02	Poor-Quality	Main Algorithm (high solar zenith angle 102-108 degrees)
03	Poor-Quality	Main Algorithm (Lunar eclipse)
04	Poor-Quality	Main Algorithm (Aurora)
05	Poor-Quality	Main Algorithm (glint)
255	No Retrieval	Fill Value 
";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/Latest_High_Quality_Retrieval {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/Latest_High_Quality_Retrieval";
        Byte _FillValue 255;
        String units "Number of Days 
";
        String long_name "The Latest High Quality BRDF Corrected DNB Radiance Retrieval";
        String valid_range "0 - 254 
";
        Float64 scale_factor 1.;
        Float64 offset 0.;
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/lat {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/lat";
        String long_name "latitude";
        String units "degrees_north";
        String _CoordinateAxisType "Lat";
        String _FillValue "-999.9";
        String valid_min "-90.0";
        String valid_max "90.0";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/Gap_Filled_DNB_BRDF-Corrected_NTL {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/Gap_Filled_DNB_BRDF-Corrected_NTL";
        Float32 _FillValue -999.9000244;
        String long_name "Gap Filled BRDF Corrected DNB Radiance";
        String units "nWatts/(cm^2 sr) 
";
        String valid_range ">=0.0 
";
        Float64 scale_factor 1.;
        Float64 offset 0.;
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/QF_Cloud_Mask {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/QF_Cloud_Mask";
        UInt16 _FillValue 65535;
        String long_name "Cloud Mask Status";
        String units "Flag, no units 
";
        String valid_range "0 - 65534 
";
        String Description "bit     Flag description key: 
0	    Day/Night 
       0=Night  1=Day 
1-3	    Land/Water Background 
		000=Land & Desert 
		001=Land no Desert 
		010=Inland Water 
		011=Sea Water 
		101=Coastal 
4-5	    Cloud Mask Quality 
		00=Poor
		01=Low 
		10=Medium 
		11=High 
6-7	    Cloud Detection Results & Confidence Indicator 
		00=Confident Clear 
		01=Probably Clear 
		10=Probably Cloudy 
		11=Confident Cloudy 
8	    Shadow Detected 
		1=Yes   0=No 
9	    Cirrus Detection (IR) (BTM15-BTM16) 
		1=Cloud  0=No Cloud 
10        Snow/Ice 
         1=Snow/Ice, 0=No Snow/Ice 
11        VI used 
  1=Yes   0=No 
12       Aurora detected 
  1=Yes   0=No 
13       Lunar eclipse detected 
  1=Yes   0=No 
";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/Snow_Flag {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/Snow_Flag";
        Byte _FillValue 255;
        String long_name "Snow/Ice Status";
        String units "Flag, no units 
";
        String valid_range "0 - 1 
";
        String Description "0 = No snow/ice 
  1 = snow/ice 
";
    }
    /HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data%20Fields/DNB_Lunar_Irradiance {
        String HDF5_OBJ_FULLPATH "/HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/DNB_Lunar_Irradiance";
        UInt16 _FillValue 65535;
        String long_name "Lunar Irradiance";
        String units "nWatts/cm^2 
";
        String valid_range "0-65534 
";
        Float64 offset 0.;
        Float64 scale_factor 0.10000000000000001;
    }
}
