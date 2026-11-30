Change Log
==========
All notable changes to this project will be documented in this file.

v1.05 - 2026-08-11 - VMLC-PV, SH
---------------------------------------
- JV_funcs.py: Removed raise in the error handling of the SIMsalabim-like performance parameter calculation functions to avoid crashing. Instead, we now return calc = False and 0 as values and an error for the performance parameter that fails.
- experiments/impedance.py: Added option to calculate and plot the magnitude and phase of the impedance
- Included the Track column when a tVG file is generated, necessary for SIMsalabim v5.36
- trPL.py: added a new experiment to perform a trPL simulation using ZimT (including test).
- aux_funcs/light_pulse.py: added a new set of functions to run a ZimT simulation for a (Gaussian) light pulse . This is used for the trPL experiment, but generalised to be used for other future experiments as well (e.g. SPV, TPC, TPV, ...)
- aux_funcs/light_pulse.py & trPL.py: added a pulse train mode (`freq`, `num_pulses`, `steps`, `G_frac`, `steps_FWHM`). If `num_pulses` is None (default) a single pulse is simulated until `t_max`, otherwise `num_pulses` pulses with repetition frequency `freq` are simulated.
- trPL.py: added `plot_trPL_pulse(session_path, output_file, freq, t_pulse, pulse=-1, ...)` to plot one or several pulses (e.g. `pulse=[1, 2, -1]`) of a pulse train simulation on a common time axis. `-1` is the last pulse in the output file, which can be fewer than `num_pulses` when ZimT stops early or on a timeout.
- trSPV.py: added a new experiment to perform a transient SPV simulation using ZimT (including test).
- utils/device_parameters.py: Added functions to create a contactless device (See Application Note 6.1 in SIMsalabim Manual (version 5.36 and higher))
- reshaped some of the test and added default input files to run the tests.
- experiments: Added steady-state tandem JV experiment (including Notebook and test)

v1.04 - 2026-02-17 - VMLC-PV, SH, JLE
---------------------------------------
- Removing the limitation for the numpy version in setup.py to allow for more flexibility in the numpy version used. Previously the version was constrained to be >=1.2 and <=2.0.0.
- Fixed bug in utils.py/update_cmd_pars: When a parameter was provided both in the main parameters, as well as in the command line parameters, the found parameter was not set to True, leading to duplicate parameters in the cmd line.
- aux_funcs/DRT.py: add a script that allows users to analyse lifetimes in transfer functions (such as an impedance experiment output current) using a time-domain approach rather than frequency domain by fitting a distribution of relaxation times to the signal. 
- plots/plots_functions.py: add plot_2x_2y to allow the user to plot a simple plot with between 1-2 curves (used in the DRT.py plotting functions)
- Notebooks/DRT.py: showcase the DRT.py script in a notebook for examples of use
- experiments/impedance.py: add code that allows a user running an IS experiment to automatically conduct DRT analysis on the resulting curve
- tests/test_DRT.py: add a pytest for the DRT module that tests all key code through the DRT.main() funciton. This allows for CLI testing.
- aux_funcs/JV_funcs.py: add a function to calculate the performance metrics of a solar cell (PCE, Voc, Jsc, FF) from a JV curve. Here we kept the old implementation of get_Voc, get_Jsc, get_FF, and get_PCE for backwards compatibility, but we also introduced the new functions matching the way performance and error estimate are calculated in SIMsalabim. This new functions are also more robust that the old ones.

v1.03 - 2025-09-24 - VMLC-PV
------------------------------------
- JV_steady_state.py, hysteresis.py, impedance.py, imps.py, EQE.py, CV.py: Added verbose output option for simulation functions made sure that we only return an integer (return code) and a message (string) from the simulation functions. This is to ensure that the return value is always an integer, never an object.
- general.py: remade the 'error_message' function to provide more informative error messages and implemented an error code 666 when multiple simulations ran in parallel failed with different error messages.
- parallel_sim.py: made the parallel output consitent between linux and windows. Improved error message when error code 91 is returned to make it easier to find which input parameters caused the error.
- JV_sweep.py: added a new experiment to perform single sweep JV simulations using zimt.
- Added a warning for Windows users in the README.md about the maximum path length of 260 characters in Windows and the issues it can cause when running simulations. Recommended to use Linux or WSL2 instead of Windows. Also created the PathChecksWin.py file to handle long paths in Windows by adding the \\?\ prefix to paths longer than 260 characters, which might help in some cases.
- Fixed some bug in the test files for the EQE simulations.

v1.02 - 2025-04-28 - VMLC-PV, SH, FE
------------------------------------
- general.py: Modified the construct_cmd to work on Windows by adding "" around the parameter names and values.
- Impedance.py: Let the function 'run_impedance_simu' return a result and message. With this update, 'result' is always a number, never an object. Handle failed to converge Voc simulation.
- Hysteresis.py: removed np.trapezoid and replaced it with scipy.integrate.trapezoid, small update to the message output.
- addons.py: Added some very simple functions to calculate the performance metrics of the solar cell. 
- get_SIMsalabim.py: fix some indentation issues.
- Removed redundant SIMsalabim folder.
- update docs.


v1.01 - 18-02-2025 - SH
------------------------
- Impedance.py: If the tolerance of the density solver (tolDens) was not strict enough when doing impedance, the calculated spectrum could be wrong/incorrect in some cases due to not high enough accuracy. As a small delta t creates a very large spike in current, we need sufficient accuracy to resolve this, hence the tolerance must be strict enough. We added a function to calculate the tolerance of the density solver to ensure that it is sufficiently strict. It is calculated using tolDens = J(t=∞) - J(t=0) / J_displacement.
- Impedance.py: Added the option to calculate impedance at open-circuit voltage (Set applied voltage *V<sub>0</sub>* to 'oc'). When set, first the Voc is calculated by SIMsalabim, after which the just calculated Voc is then used as the applied voltage for the impedance calculation.
- Hysteresis.py: Included the calculation of the hysteresis index (HI). The HI is defined as the area between the forward and backward scan normalised over the spanned area of the curves.


v1 - 2024-10-16 - VMLC-PV
--------------------------
- Initial release of the project.
- Includes new test and documentation.
- added varFile as an input for the experiment functions.
- added turn_off_autoTidy as a kwargs for the experiment functions to avoid autoTidy when not using threadsafe functions.
- created setup.py and requirements.txt files.
