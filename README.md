# civitas

## 1. Scope

`civitas` is a Python-based GIS application for analysing the spatial distribution and functional composition of urban points of interest (POIs).

The analysis uses six functional groups:

- `education`
- `healthcare`
- `transport`
- `commerce`
- `public_services`
- `culture_leisure`

The application classifies POIs, allocates them to a regular spatial grid, calculates cell-level and city-level indicators, and generates an interactive map.

The indicators describe the distribution and functional composition of mapped POIs. They do not directly measure service accessibility, capacity, quality, demand, or population coverage.

## 2. Data sources and processing

### 2.1. City boundaries

City boundaries are retrieved through OSMnx geocoding.

The resulting geometry is validated, transformed to EPSG:4326, and combined into a single polygon or multipolygon.

### 2.2. Points of interest

POI data are retrieved from Overture Maps Places using the Overture Maps CLI.

The initial download covers the bounding box of the selected city. Places are filtered against the city boundary using representative points. Original place geometries are preserved.

### 2.3. Caching

Retrieved boundaries, raw POI data, and filtered POI data are cached locally in `cache/`.

Versioned filenames are used for filtered POI datasets.

## 3. POI classification

Each POI is assigned to one of six functional groups using Overture Maps category attributes.

Classification follows two stages:

1. `basic_category` is matched against the classification lookup.
2. If no match is found, taxonomy attributes are examined.

Taxonomy tokens are evaluated in this order:

1. `primary`
2. `hierarchy`, from the most specific level to the least specific level
3. `alternates`

The first matching category determines the assigned functional group. POIs without a matching category remain unclassified.

### 3.1. Classification coverage

\[
C = \frac{N_c}{N_t}\times 100
\]

Where:

- \(C\) — classification coverage (%)
- \(N_c\) — number of classified POIs
- \(N_t\) — total number of loaded POIs

Coverage describes the classification of records returned by the data provider. It does not measure real-world POI completeness.

## 4. Spatial framework

### 4.1. Coordinate reference system

Spatial calculations use a projected metric CRS estimated from the city boundary.

### 4.2. Grid construction

The grid consists of square cells. The cell size is selected at runtime:

| Option | Cell size |
|---|---:|
| Detailed | 250 m |
| Standard | 500 m |
| General overview | 1,000 m |

The default cell size is 500 m.

Each grid cell is intersected with the city boundary. Cells with zero intersection area are excluded. Boundary cells may therefore have smaller areas than interior cells.

### 4.3. POI allocation

Classified POI geometries are intersected with the city boundary. A representative point is generated for each resulting geometry and used for grid allocation.

Spatial allocation uses the `intersects` predicate.

If a representative point intersects multiple grid cells, it is assigned to the cell with the smallest `grid_id`. Each POI is counted no more than once.

## 5. Indicators

Let:

- \(i\) — grid cell
- \(k\) — functional group
- \(K=6\) — number of functional groups
- \(n_{ik}\) — number of POIs in group \(k\) and cell \(i\)
- \(A_i\) — actual area of cell \(i\), in km²
- \(N_i\) — total number of classified POIs in cell \(i\)

### 5.1. Functional counts

\[
n_{ik} = \text{count of POIs in group } k
\]

Six group-specific counts are retained for each cell.

### 5.2. Object count

\[
N_i = \sum_{k=1}^{K} n_{ik}
\]

Output: `object_count`.

### 5.3. Functional density

\[
D_i = \frac{N_i}{A_i}
\]

Output: `functional_density`.

Unit: POIs/km².

The denominator is the actual area of the grid cell after intersection with the city boundary.

### 5.4. Functional presence

\[
P_i = \sum_{k=1}^{K} I(n_{ik}>0)
\]

Where \(I\) is an indicator function equal to 1 when the condition is true and 0 otherwise.

Output: `functional_presence`.

Range: 0–6.

### 5.5. Dominant function

\[
F_i = \operatorname*{arg\,max}_{k} n_{ik}
\]

The group with the highest POI count is assigned as the dominant function. Ties are classified as `mixed`. Empty cells are assigned `None`.

Output: `dominant_function`.

### 5.6. Shannon entropy

\[
p_{ik} = \frac{n_{ik}}{N_i}
\]

\[
H_i = -\sum_{k=1}^{K} p_{ik}\ln(p_{ik})
\]

Where \(p_{ik}\) is the proportion of group \(k\) in cell \(i\).

Range:

\[
0 \leq H_i \leq \ln(6)
\]

Higher values indicate a more even distribution of POIs across functional groups. Lower values indicate greater concentration in fewer groups.

Output: `shannon_entropy`.

### 5.7. Normalized Shannon entropy

\[
H_{i,norm} = \frac{H_i}{\ln(K)}
\]

Where \(K=6\).

Range: 0–1.

Output: `shannon_normalized`.

Entropy is calculated for every non-empty cell, without a minimum POI count threshold. Empty cells receive `NaN` for both entropy indicators.

## 6. City-level statistics

The city-level summary includes:

- Total grid cells and total grid area.
- Total classified POIs.
- City-wide functional density.
- Mean cell-level functional density.
- Occupied and empty cell counts and percentages.
- Mean functional presence across all cells and occupied cells.
- City-wide Shannon entropy and normalized Shannon entropy.
- Mean local Shannon entropy and mean local normalized Shannon entropy.
- Number and percentage of cells with calculated Shannon entropy.
- Total POI counts for each functional group.

### 6.1. City-wide functional density

\[
D_{city} = \frac{\sum_i N_i}{\sum_i A_i}
\]

### 6.2. Mean cell density

\[
\overline{D} = \frac{1}{G}\sum_{i=1}^{G}D_i
\]

Where \(G\) is the total number of grid cells.

### 6.3. Occupied cell percentage

\[
O = \frac{G_{occupied}}{G}\times 100
\]

A cell is occupied when \(N_i>0\).

### 6.4. City-wide Shannon entropy

Let the total number of POIs in functional group \(k\) be:

\[
N_k = \sum_i n_{ik}
\]

The city-wide functional proportion is:

\[
p_k = \frac{N_k}{\sum_{k=1}^{K}N_k}
\]

City-wide entropy is:

\[
H_{city} = -\sum_{k=1}^{K}p_k\ln(p_k)
\]

Normalized city-wide entropy is:

\[
H_{city,norm} = \frac{H_{city}}{\ln(K)}
\]

City-wide entropy is calculated from aggregated functional counts, not from the mean of local cell entropy values.

### 6.5. Mean local entropy

\[
\overline{H} = \frac{1}{M}\sum_{i\in O}H_i
\]

Where \(O\) is the set of occupied cells and \(M\) is the number of occupied cells with calculated entropy.

The normalized equivalent is calculated using \(H_{i,norm}\).

## 7. Visualization

The interactive dashboard is generated using Folium and OpenStreetMap tiles.

Available thematic layers:

- Functional density
- Normalized Shannon entropy
- Functional presence
- Dominant urban function

The dashboard includes a layer selector, a dynamic legend, and a cell-fill intensity control.

The functional density colour scale uses the 98th percentile of positive density values as its upper display limit. This affects visualization only; calculated density values are not capped.

The dashboard is saved as `civitas_dashboard.html`.

## 8. Output files

For each city, results are saved in:

`outputs/{city_slug}/`

| File | Description |
|---|---|
| `civitas_dashboard.html` | Interactive thematic map |
| `civitas_analysis.geojson` | Grid geometries and calculated indicators |
| `civitas_analysis.csv` | Grid attributes without geometry |
| `civitas_summary.csv` | City-level statistics, classification summary, and cell size |

## 9. Limitations

- POI coverage depends on the data available from Overture Maps.
- Classification depends on provider-supplied categories and the implemented lookup rules.
- Classification coverage does not measure real-world data completeness.
- Representative-point allocation simplifies the spatial representation of POIs and may affect the assignment of large or irregular geometries.
- Functional density measures mapped POI counts per unit area. It does not account for facility size, capacity, service quality, or demand.
- Functional presence and Shannon entropy describe the composition of mapped POIs, not the adequacy of urban services.
- Results depend on the selected boundary, grid resolution, source data, and classification rules.

## 10. Installation

```bash
git clone https://github.com/imvlg/civitas.git
cd civitas

python -m venv .venv
```

Activate the environment.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 11. Execution

```bash
python main.py
```

Enter a city name and select the grid resolution. The application retrieves or loads cached data, classifies POIs, calculates spatial indicators, saves the results, and opens the interactive dashboard in a browser.

The dashboard is served locally through an HTTP server bound to `127.0.0.1`. Keep the terminal open while using the dashboard. Press `Ctrl+C` to stop the server.