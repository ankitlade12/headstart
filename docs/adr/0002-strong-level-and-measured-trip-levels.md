# The strong level is fixed from the literature, and each action has a measured trip level

The strong level is 0.085 g (83 cm/s²), measured on the larger horizontal component with each axis's resting offset removed. That is the lower edge of intensity VI in the Worden et al. (2012) conversion used by ShakeMap and ShakeAlert. It is fixed, not tuned. Only 7 recordings reach it, and tuning the definition of "strong" on them would make every result circular.

The measured-shaking override fires each action at its own measured trip level. The alarm, the elevator and the exits fire at the strong level. The gas valve fires at about 0.15 g, a choice marked unverified: certified seismic gas valves must stay open at 0.10-0.15 g (FM 7431, after ASCE 25-16, via a secondary source).

## Considered options

- **Tune the strong level on the data.** This is circular, as above. The research also advises keeping the level fixed and tuning the decision instead (docs/research/eew-parameters.md §1.4).
- **Fire every action once shaking reaches the strong level** (the first spec). This closes the gas below the level where certified valves must stay open, against the facility manager's need for few false shutdowns.
- **The vector sum of the axes.** It reads up to √3 higher and does not match ShakeMap. On device 006 in the 2018 M7.2, the peak is 186 gal as a horizontal vector and 136 gal on the larger component.

## Consequences

- One definition serves the training labels, the override and the strong-shaking clock behind seconds gained.
- Between 0.085 and 0.15 g of measured shaking, the gas stays open unless the forecast closes it.
