"""Functions to run a ZimT simulation using a (Gaussian) light pulse"""
######### Package Imports #########################################################################

import os, sys
import numpy as np
import pandas as pd
import scipy as sp
# import pySIMsalabim
## Import pySIMsalabim, if not successful, add the parent directory to the system path
try :
    import pySIMsalabim as sim
except ImportError:
    # Add the parent directory to the system path
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
    import pySIMsalabim as sim

from pySIMsalabim.utils import general as utils_gen
from pySIMsalabim.utils.utils import *
from pySIMsalabim.utils.device_parameters import *

######### Function Definitions ####################################################################
def create_spectrum(I_pulse, wavelength, FWHM, session_path, spectrum_name, spectrum_path = '', lambda_min=280E-9, lambda_max=4000E-9, lambda_step=1E-9):
    ''' Create a spectrum file with monochrqamtic wavelength, which contains the wavelength (lambda) and the irradiance (I) for each wavelength. 
    The spectrum is defined as a Gaussian pulse with the specified parameters.

    Parameters
    ----------
    I_pulse : float
        The intensity of the pulse in photons/m^2/pulse
    wavelength : float
        The wavelength of the pulse in meters
    FWHM : float
        The full width at half maximum (FWHM) of the pulse
    session_path : string
        The path to the session folder, which is the working directory for the simulation
    spectrum_name : string
        The name of the spectrum file to create, which will be saved in the session path/spectrum_path
    spectrum_path : string, optional
        The path to the folder where the spectrum file will be saved, relative to the session path, by default ''
    lambda_min : float, optional
        The minimum wavelength to include in the spectrum, by default 280E-9
    lambda_max : float, optional
        The maximum wavelength to include in the spectrum, by default 4000E-9
    lambda_step : float, optional
        The wavelength step to use in the spectrum, by default 1E-9
    
    Returns
    -------
    string
        The path to the created spectrum file, relative to the session path
    '''
    
    # Cover the entire lambda range, even though most will be zero
    lambdas = np.arange(lambda_min, lambda_max, lambda_step)
    I = np.zeros(len(lambdas))

    # Calculate the Irradiance for the given wavelength
    Irr = (I_pulse*sp.constants.h*sp.constants.c/wavelength)*(np.sqrt(np.pi/(4 * np.log(2)))/FWHM)/1E-9 

    # Create a dataframe with the wavelengths and Irr
    df = pd.DataFrame({'lambda': lambdas, 'I': I})

    # find the column where lambda is closest to the main pulse wavelength and add the irradiance for that wavelength
    closest_index = (np.abs(lambdas - wavelength)).argmin()
    df.loc[closest_index, 'I'] = Irr

    # Save the dataframe to a csv file
    df.to_csv(os.path.join(session_path,spectrum_path, spectrum_name), index=False, sep = ' ', float_format='%.3e')

    return os.path.join(spectrum_path, spectrum_name)

def gaussian_pulse(time, t_pulse, FWHM):
    ''' Normalised Gaussian light pulse (peak = 1) evaluated on a time array. G is forced to 0 at the first time point (t=0).

    Parameters
    ----------
    time : array
        The time array
    t_pulse : float
        The center of the pulse in time
    FWHM : float
        The full width at half maximum (FWHM) of the pulse

    Returns
    -------
    array
        The generation profile (G_frac) for each time point
    '''
    sigma = FWHM/(2*np.sqrt(2*np.log(2)))
    G = np.exp(-((np.asarray(time) - t_pulse)/(sigma*np.sqrt(2)))**2) # Input Function (Gaussian Laser Pulse)
    G[0] = 0 # Force G=0 at t=0
    return G

def create_tVG_light_pulse(tmax, tVG_name, session_path, t_scale = 'lin', t_step = 1E-9, t_pulse = 40E-9, FWHM = 2E-9, freq = None, num_pulses = None, steps = 1000, G_frac = 1, steps_FWHM = 200):
    ''' Create a tVG file for a light pulse simulation, which contains the time (t), the external voltage (Vext), the generation profile (G_frac) and the Track state for each time step. 
    The generation profile is defined as a Gaussian pulse with the specified parameters.

    Two modes are available:

    - single pulse (num_pulses is None, default): one pulse, simulated from t=0 until tmax, using t_scale and t_step.
    - pulse train (num_pulses is not None): num_pulses pulses with a repetition frequency freq. Each period (1/freq) is
      resolved with a fine linear grid (FWHM/steps_FWHM) over the pulse followed by 'steps' logarithmically spaced points until the end of the period ('log' t_scale), 
      or with 'steps' linearly spaced points over the period ('lin' t_scale). The grid of one pulse is then repeated num_pulses times. tmax and t_step are ignored in this mode.
      The Track column is 1 at the end of the first period and 3 at the end of the following periods.

    Parameters
    ----------
    tmax : float
        The maximum time for the experiment (single pulse only)
    tVG_name : string
        The name of the tVG file to create, which will be saved in the session path
    session_path : string
        The path to the session folder, which is the working directory for the simulation
    t_scale : string, optional
        The time scale to use for the time array, which can be 'lin' for linear or 'log' for logarithmic, by default 'lin'
    t_step : float, optional
        The time step when using a linear scale and the shortest timestep using a logarithmic scale (single pulse only), by default 1E-9. Note: Make sure the time step is small enough to accurately describe the laser pulse, as defined by the FWHM.
    t_pulse : float, optional
        The center of the pulse in time (within each period for a pulse train). Make sure it is far enough from t=0 otherwise first part of pulse will be cut, 
        resulting in lower number of photons, by default 40E-9
    FWHM : float, optional
        The full width at half maximum (FWHM) of the pulse, by default 2E-9
    freq : float, optional
        The repetition frequency of the pulses in Hz, required when num_pulses is not None, by default None
    num_pulses : int, optional
        The number of pulses. If None, a single pulse is simulated until tmax, by default None
    steps : int, optional
        The number of time steps per pulse, i.e. per period 1/freq (pulse train only), by default 1000. For t_scale = 'lin' this is the total number of points per pulse. For t_scale = 'log' this is the number of points after the pulse; the pulse itself (from t=0 to t_pulse + 2*FWHM) is resolved with an additional fixed step of FWHM/steps_FWHM.
    G_frac : float, optional
        Scaling factor applied to the generation profile, by default 1
    steps_FWHM : int, optional
        The number of time steps per FWHM used to resolve the pulse for t_scale = 'log' (pulse train only), i.e. the time step over the pulse is FWHM/steps_FWHM, by default 200

    Returns
    -------
    int
        0 if the tVG file is created successfully, -1 if there is an error
    string
        A message indicating the success or failure of the tVG file creation
    '''

    if num_pulses is None:
        ########### Single pulse until tmax ###########
        numPointsDecade = 1000 # Number of points per decade for the logarithmic time array

        if t_scale == 'lin':
            # Create a linear time array from 0 to tmax with a step of tstep
            time = np.arange(0, tmax+ t_step, t_step)
        else:
            # Create a logarithmic time array from tstep to tmax
            steps = int(np.ceil(np.log10(tmax/t_step) * numPointsDecade))
            time = np.logspace(np.log10(t_step), np.log10(tmax), num=steps) 
            # Insert t=0 at the beginning of the time array, as this is skipped in the logspace
            time = np.insert(time, 0, 0)

        G = gaussian_pulse(time, t_pulse, FWHM)
        Track = np.zeros(len(time),dtype=int) # Track state array, fixed to 0
        float_format = '%.4e'
    else:
        ########### Pulse train with frequency freq ###########
        if freq is None or freq <= 0:
            return -1, 'A positive freq must be specified when num_pulses is not None'
        if num_pulses < 1:
            return -1, 'num_pulses must be at least 1'

        t_period = 1 / freq # Duration of one period
        pulse_stop = t_pulse + FWHM*2 # End of the finely resolved part of the pulse
        if pulse_stop >= t_period:
            return -1, f'The pulse (t_pulse + 2*FWHM = {pulse_stop:.3e} s) does not fit in one period (1/freq = {t_period:.3e} s)'

        if t_scale == 'log':
            t_step_pulse = FWHM / steps_FWHM # steps_FWHM time steps per FWHM to accurately capture the shape of the pulse
            time_ = np.arange(t_step_pulse, pulse_stop, t_step_pulse)
            time_ = np.insert(time_, 0, 0) # Start at t=0
            # After the pulse, use a logarithmic time scale until the end of the period
            time_ = np.concatenate((time_[:-1], np.geomspace(time_[-1], t_period, steps)))
        else:
            time_ = np.linspace(0, t_period, steps)
            if t_pulse not in time_:
                # Make sure the pulse maximum is part of the time array
                time_ = np.sort(np.concatenate((time_, [t_pulse])))

        G_ = gaussian_pulse(time_, t_pulse, FWHM) # Generation profile of one period

        # Track is 1 at the end of the first period and 3 at the end of the following periods
        Track_first = np.zeros(len(time_), dtype=int)
        Track_first[-1] = 1
        Track_next = np.zeros(len(time_), dtype=int)
        Track_next[-1] = 3

        # Repeat the period num_pulses times, skipping t=0 of the repeated periods as it equals the end of the previous one
        time = np.concatenate([time_] + [time_[1:] + n*t_period for n in range(1, num_pulses)])
        G = np.concatenate([G_] + [G_[1:]] * (num_pulses - 1))
        Track = np.concatenate([Track_first] + [Track_next[1:]] * (num_pulses - 1))

        # Make sure the precision of the time column is sufficient to distinguish subsequent time values
        res = abs(np.log10(np.max(time)) - np.log10(FWHM/10)) 
        float_format = f'%.{int(np.ceil(res)+2)}e'

    V = np.zeros(len(time)) # Voltage array

    # Write to the tVG file
    tVG = pd.DataFrame({'t': time, 'Vext': V, 'G_frac': G*G_frac})
    tVG['Track'] = Track.astype(int) # Add the Track column separately, as it must be an integer and the other columns are floats

    # Drop duplicate time values, which can occur when the time step is smaller than the precision of the time values. SIMsalabim stops on duplicate times. Keep the first occurrence.
    tVG = tVG.drop_duplicates(subset=['t'], keep='first')

    tVG.to_csv(os.path.join(session_path,tVG_name), index=False, sep = ' ', float_format=float_format)

    msg = 'Success'
    retval = 0

    return retval, msg

def run_light_pulse_simu(zimt_simulation_setup, session_path, t_max, t_scale, t_step, t_pulse, FWHM, genProfile, spectrum_type = 'laser', I = 6E15, wavelength = 640E-9, run_mode=False, tVG_name = 'tVG.txt', tj_name = 'tj.dat',log_name = 'log.txt', varFile ='none', cmd_pars=None, turnoff_autoTidy = True, verbose = False, threadsafe = False, freq = None, num_pulses = None, steps = 1000, G_frac = 1, steps_FWHM = 200, prepare_sandbox = None, keep_tmp = False):
    ''' Run a ZimT simulation for a (gaussian) light pulse, or a train of light pulses when num_pulses is not None. The function will create the necessary tVG file, as well as take into account the type of generation profile specified by the user, and create the necessary spectrum file if needed. 
    Blocking layers (contactless device) are not handled here, see create_contactless_device in utils/device_parameters.py.
    
    Parameters
    ----------
    zimt_simulation_setup : string
        The name of the ZimT device parameters file, which should be located in the session path
    session_path : string
        The path to the session folder, which is the working directory for the simulation
    t_max : float
        The maximum time for the experiment (single pulse only)
    t_scale : string
        The time scale to use for the time array, which can be 'lin' for linear or 'log' for logarithmic
    t_step : float
        The time step for the tVG file (single pulse only)
    t_pulse : float
        The center of the pulse in time (within each period for a pulse train). Make sure it is far enough from t=0 otherwise first part of pulse will be cut, resulting in lower number of photons
    FWHM : float
        The full width at half maximum (FWHM) of the pulse
    genProfile : string
        The type of generation profile to use, which can be 'calc' for a calculated generation profile based on a spectrum, 'none' for no generation profile (in which case the generation rate should be specified in the simulation setup file or through cmd_pars), or a filename for a user supplied generation profile (in which case the file should be located in the session path)
    spectrum_type : string, optional
        The type of spectrum to use for the calculated generation profile, which can be 'laser' for a Gaussian spectrum based on the specified intensity, wavelength, and FWHM, or 'setup' to use the spectrum as specified in the simulation setup file, by default 'laser'
    I : float, optional
        The intensity of the pulse in photons/m^2/pulse, only used when genProfile is 'calc' and spectrum_type is 'laser', by default 6E15
    wavelength : float, optional
        The wavelength of the pulse in meters, only used when genProfile is 'calc' and spectrum_type is 'laser', by default 640E-9
    run_mode : bool, optional
        True when called from a user interface (e.g. The Shell), False when called directly from a script or notebook. With True, a message describing the outcome of the run is returned and nothing is printed to the console, by default False
    tVG_name : string, optional
        The name of the tVG file, by default 'tVG.txt'
    tj_name : string, optional
        The name of the tJ file, by default 'tj.dat'
    log_name : string, optional
        The name of the log file, by default 'log.txt'
    varFile : string, optional
        The name of the var file to create, by default 'none'. If 'none', no var file will be created and the varFile parameter will not be passed to ZimT.
    cmd_pars : list of dict, optional
        A list of dictionaries with the parameters to update in the simulation setup file, where each dictionary should have the format {'par': 'parameter_name', 'val': 'parameter_value'}, by default None
    turnoff_autoTidy : bool, optional
        Whether to turn off the autoTidy option in ZimT, by default True
    verbose : bool, optional
        Use verbose output, by default False
    threadsafe : bool, optional
        Whether to force run the simulation in a thread-safe way, by default False
    freq : float, optional
        The repetition frequency of the pulses in Hz, required when num_pulses is not None, by default None
    num_pulses : int, optional
        The number of pulses. If None, a single pulse is simulated until t_max, by default None
    steps : int, optional
        The number of time steps per pulse, i.e. per period 1/freq (pulse train only), by default 1000. For t_scale = 'lin' this is the total number of points per pulse. For t_scale = 'log' this is the number of points after the pulse; the pulse itself (from t=0 to t_pulse + 2*FWHM) is resolved with an additional fixed step of FWHM/steps_FWHM.
    G_frac : float, optional
        Scaling factor applied to the generation profile, by default 1
    steps_FWHM : int, optional
        The number of time steps per FWHM used to resolve the pulse for t_scale = 'log' (pulse train only), i.e. the time step over the pulse is FWHM/steps_FWHM, by default 200
    prepare_sandbox : callable, optional
        Only used for a filesafe run (threadsafe = True): function that modifies the inputs inside the sandbox, see run_simulation_filesafe, by default None
    keep_tmp : bool, optional
        Only used for a filesafe run (threadsafe = True): keep the sandbox, also after a successful run, by default False

    Returns
    -------
    int        
        Return code of the ZimT run (0, 2 and 95 mean a successful run, see SUCCESS_CODES in utils/general.py), 
        or -1 if the tVG file could not be created or the user supplied generation profile file was not found
    string     
        A message indicating the success or failure of the simulation
    '''
    # Use an absolute path, so file names that already contain session_path are not joined with it a second time
    session_path = os.path.abspath(session_path)
    
    # Create tVG for light pulse
    result, message = create_tVG_light_pulse(t_max, tVG_name, session_path, t_scale, t_step, t_pulse, FWHM, freq=freq, num_pulses=num_pulses, steps=steps, G_frac=G_frac, steps_FWHM=steps_FWHM)

    # Check if tVG file is created
    if result == 0:

        # Define mandatory options for ZimT:
        lp_args = [{'par':'dev_par_file','val':zimt_simulation_setup},
                        {'par':'tVGFile','val':tVG_name},
                        {'par':'tJFile','val':tj_name},
                        {'par':'varFile','val':varFile},
                        {'par':'logFile','val':log_name},
                        {'par':'genProfile','val':genProfile}]

        # Set the appropriate parameters for the specified genProfile
        if genProfile == 'calc':
            # Create spectrum if the option 'laser' has been specified, otherwise we use the spectrum as specified in the simulation setup
            if spectrum_type == 'laser':
                spectrum = create_spectrum(I, wavelength, FWHM, session_path, 'spectrum.txt', '../Data' )
                lp_args.append({'par':'spectrum', 'val':spectrum})
        elif genProfile != 'none': # genProfile must be userFile, thus this is the filename
            # Check if the file exists first
            if not os.path.isfile(os.path.join(session_path, genProfile)):
                msg = f'User supplied generation profile file not found: {os.path.join(session_path, genProfile)}'
                return -1, msg
        
        if turnoff_autoTidy:
            lp_args.append({'par':'autoTidy','val':'0'})
        
        if cmd_pars is not None:
            lp_args = update_cmd_pars(lp_args, cmd_pars)

        if threadsafe:
            result, message = utils_gen.run_simulation_filesafe('zimt', lp_args, session_path, run_mode, verbose=verbose, prepare_sandbox=prepare_sandbox, keep_tmp=keep_tmp)
        else:
            result, message = utils_gen.run_simulation('zimt', lp_args, session_path, run_mode, verbose=verbose)

    return result, message
def write_time_trace(df, output_file):
    ''' Write a time trace (DataFrame with a time column 't') to a whitespace separated file, with enough digits to distinguish 
    subsequent time values. With a pulse train, the time steps in the later pulses can be many orders of magnitude smaller 
    than the time itself (e.g. 1E-11 s steps at t = 1E-3 s).

    Parameters
    ----------
    df : DataFrame
        The data to write, with the time in column 't'
    output_file : string
        The path of the file to write
    '''
    dt = np.diff(df['t'].values)
    dt_min = dt[dt > 0].min() if np.any(dt > 0) else 0
    t_end = df['t'].abs().max()
    if dt_min > 0 and t_end > 0:
        num_digits = max(3, int(np.ceil(np.log10(t_end/dt_min))) + 2)
    else:
        num_digits = 3
    df.to_csv(output_file, index=False, sep = ' ', float_format=f'%.{num_digits}e')

def run_light_pulse_experiment(zimt_device_parameters, session_path, t_max, t_scale, t_step, t_pulse, FWHM, process_tj, layer_indices = None, 
                               genProfile = 'calc', spectrum_type = 'laser', I = 6E15, wavelength = 640E-9, G_ehp = 1E31, lyr_idx_gen = None, 
                               contactless_device = False, format_output = True, clean_simulation_setup = True, run_mode = False, 
                               tVG_name = 'tVG.txt', output_file = 'output.dat', tj_name = 'tj.dat', log_name = 'log.txt', varFile = 'none', 
                               block_layer_file = 'Block.txt', freq = None, num_pulses = None, steps = 1000, G_frac = 1, steps_FWHM = 200, 
                               extra_cmd_pars = None, **kwargs):
    ''' Run a light pulse experiment with ZimT (e.g. trPL, trSPV) and write the signal computed from the tj file to output_file.
    This handles everything the light pulse experiments have in common: the UUID file names, the layer index checks, the uniform 
    generation rate for genProfile = 'none', the contactless device (blocking layers, in the session folder or in the sandbox of a 
    filesafe run), the run itself (see run_light_pulse_simu), and restoring the simulation setup and formatting the outputs afterwards.
    The experiment only provides process_tj, which turns the tj data into the signal.

    Parameters
    ----------
    zimt_device_parameters : string
        The name of the ZimT device parameters file, which should be located in the session path
    session_path : string
        The path to the session folder, which is the working directory for the simulation
    t_max : float
        The maximum time for the experiment (single pulse only)
    t_scale : string
        The time scale to use for the time array, which can be 'lin' for linear or 'log' for logarithmic
    t_step : float
        The time step (single pulse only)
    t_pulse : float
        The center of the pulse in time (within each period for a pulse train)
    FWHM : float
        The full width at half maximum (FWHM) of the pulse
    process_tj : callable
        Function process_tj(data_tj, lyr_offset) that returns a DataFrame with the signal (time in column 't') from the tj data (DataFrame). 
        lyr_offset is the number to add to a layer index of the original device to get the index of that layer in the tj file 
        (1 for a contactless device, as the first blocking layer is l1, 0 otherwise). It is called before the outputs are formatted.
    layer_indices : dict, optional
        Layer indices to check, {description: index}, with indices starting from 1 for the first layer of the original device 
        (i.e. without blocking layers). A run with an index outside the device is not started, by default None
    genProfile : string, optional
        The type of generation profile to use, either 'calc', 'none', or a file name, by default 'calc'
    spectrum_type : string, optional
        The type of spectrum to use, either 'setup' or 'laser', by default 'laser'
    I : float, optional
        The intensity of the pulse in photons/m^2/pulse, only used if spectrum_type is 'laser', by default 6E15
    wavelength : float, optional
        The wavelength of the pulse in meters, only used if spectrum_type is 'laser', by default 640E-9
    G_ehp : float, optional
        The generation rate in m^-3 s^-1 of layer lyr_idx_gen, only used if genProfile is 'none', by default 1E31
    lyr_idx_gen : int, optional
        The index of the layer that gets the generation rate G_ehp when genProfile is 'none' (original device), by default None
    contactless_device : bool, optional
        Whether to use a contactless device architecture, which adds blocking layers to the simulation setup, by default False
    format_output : bool, optional
        Whether to format the output files to remove the blocking layers and update the layer indices back to their original values, by default True
    clean_simulation_setup : bool, optional
        Whether to restore the simulation setup to its original state (without blocking layers) and remove the blocking layer file after a run 
        with a contactless device, by default True. A filesafe run never changes the simulation setup in the session folder.
    run_mode : bool, optional
        True when called from a user interface, False when called directly from a script or notebook, by default False
    tVG_name : string, optional
        The name of the tVG file to create, by default 'tVG.txt'
    output_file : string, optional
        The name of the output file to create with the signal, by default 'output.dat'
    tj_name : string, optional
        The name of the tj file to create, by default 'tj.dat'
    log_name : string, optional
        The name of the log file to create, by default 'log.txt'
    varFile : string, optional
        The name of the var file to create, by default 'none'
    block_layer_file : string, optional
        The name of the blocking layer file, by default 'Block.txt'
    freq : float, optional
        The repetition frequency of the pulses in Hz, required when num_pulses is not None, by default None
    num_pulses : int, optional
        The number of pulses. If None, a single pulse is simulated until t_max, by default None
    steps : int, optional
        The number of time steps per pulse (pulse train only), by default 1000
    G_frac : float, optional
        Scaling factor applied to the generation profile, by default 1
    steps_FWHM : int, optional
        The number of time steps per FWHM used to resolve the pulse for t_scale = 'log' (pulse train only), by default 200
    extra_cmd_pars : list of dict, optional
        Parameters the experiment needs (e.g. specialOutput), added to the user's cmd_pars (the user's values take precedence), by default None
    **kwargs : dict
        Additional keyword arguments:

        - verbose : bool, print the console output of the simulation, by default False
        - UUID : str, added to the names of the tVG, tj, log, Var and output files, by default ''
        - cmd_pars : List of dict with additional command line parameters (par, val keys), using the layer indices of the original device, by default None
        - threadsafe : bool, run a filesafe run (see run_simulation_filesafe), by default True on Windows and False otherwise
        - keep_tmp : bool, keep the sandbox of a filesafe run, also after a successful run, by default False
        - turnoff_autoTidy : bool, turn off the autoTidy function of SIMsalabim, by default True for normal runs and False for filesafe runs

    Returns
    -------
    int
        Return code of the ZimT run (0, 2 and 95 mean a successful run, 97 a timeout with partial results), or -1 if a layer index 
        is out of bounds, G_ehp has no layer, the contactless device could not be created or the tj file was not found
    string
        Return message to display on the UI, for both success and failed
    '''
    # Use an absolute path, so file names that already contain session_path are not joined with it a second time
    session_path = os.path.abspath(session_path)
    verbose = kwargs.get('verbose', False) # Check if the user wants to see the console output
    UUID = kwargs.get('UUID', '') # Check if the user wants to add a UUID to the file names
    # Copy, so the caller's list is not changed
    cmd_pars = [dict(par) for par in kwargs.get('cmd_pars', None) or []]
    # Filesafe runs are the default on Windows, where they are necessary for parallel simulations
    threadsafe = kwargs.get('threadsafe', os.name == 'nt') # Check if the user wants a filesafe run (in its own sandbox, see run_simulation_filesafe)
    keep_tmp = kwargs.get('keep_tmp', False) # Keep the sandbox of a filesafe run, also after a successful run
    turnoff_autoTidy = kwargs.get('turnoff_autoTidy', None) # Check if the user wants to turn off the autoTidy function in SIMsalabim
    if turnoff_autoTidy is None: 
        turnoff_autoTidy = not threadsafe

    # Update the file names with the UUID
    dum_str = f'_{UUID}' if UUID != '' else ''
    tj_name = os.path.join(session_path, tj_name)
    output_file = os.path.join(session_path, output_file)
    tVG_name = os.path.join(session_path, tVG_name)
    log_name = os.path.join(session_path, log_name)
    if UUID != '':
        tj_file_name_base, tj_file_name_ext = os.path.splitext(tj_name)
        tj_name = tj_file_name_base + dum_str + tj_file_name_ext 
        tVG_name_base, tVG_name_ext = os.path.splitext(tVG_name)
        tVG_name = tVG_name_base + dum_str + tVG_name_ext
        log_name_base, log_name_ext = os.path.splitext(log_name)
        log_name = log_name_base + dum_str + log_name_ext
        output_file_base, output_file_ext = os.path.splitext(output_file)
        output_file = output_file_base + dum_str + output_file_ext
        if varFile != 'none':
            var_file_base, var_file_ext = os.path.splitext(varFile)
            varFile = var_file_base + dum_str + var_file_ext
            varFile = os.path.join(session_path,varFile)

    # Remove the output and tj files of a previous run, so that old results cannot be mistaken for the results of this run
    for old_file in [output_file, tj_name]:
        if os.path.isfile(old_file):
            os.remove(old_file)

    # Parameters the experiment needs, unless the user set them
    user_pars = {par['par'] for par in cmd_pars}
    for par in extra_cmd_pars or []:
        if par['par'] not in user_pars:
            cmd_pars.append(dict(par))

    # When not using a calculated or user-defined generation profile, the generation rate must be specified in the layer parameters file. 
    # Therefore, we add the generation rate to the command line parameters to update the layer parameters file accordingly.
    if genProfile == 'none':
        if lyr_idx_gen is None:
            return -1, "genProfile = 'none' needs the index of the layer with the generation rate G_ehp."
        cmd_pars.append({'par': f'l{lyr_idx_gen}.G_ehp', 'val': str(G_ehp)})

    # Check if the layer indices specified by the user make sense given the original device architecture, 
    # i.e. without blocking layers (they can still be in the setup when a previous run kept them, clean_simulation_setup = False)
    dev_pars,layers = load_device_parameters(session_path, zimt_device_parameters)
    num_device_layers = len([layer for layer in layers[1:] if not (contactless_device and layer[2] == block_layer_file)])
    checks = dict(layer_indices or {})
    if genProfile == 'none':
        checks['layer with the generation rate'] = lyr_idx_gen
    for description, idx in checks.items():
        if idx is not None and not 1 <= idx <= num_device_layers:
            msg = f'Layer index {idx} ({description}) is out of bounds for the used device architecture. The device has only {num_device_layers} layer(s).'
            return -1, msg

    # Add the blocking layers to the simulation setup if a contactless device architecture is used.
    # A filesafe run (threadsafe) does this inside its sandbox only, so the simulation setup in the session folder is never changed.
    prepare_sandbox = None
    original_setup_text = None
    if contactless_device:
        if threadsafe:
            def prepare_sandbox(sandbox, simulation_setup, cmd_pars_sandbox):
                returncode, cmd_pars_sandbox, _ = create_contactless_device(sandbox, simulation_setup, block_layer_file=block_layer_file, cmd_pars = cmd_pars_sandbox)
                if returncode != 0:
                    raise ValueError(f'Could not create a contactless device from {simulation_setup}.')
                return cmd_pars_sandbox
        else:
            # Keep the exact text of the setup, so it can be restored byte for byte after the run (if not converted already)
            if num_device_layers == len(layers)-1:
                with open(os.path.join(session_path, zimt_device_parameters), encoding='utf-8') as fp:
                    original_setup_text = fp.read()
            returncode, cmd_pars, block_layer_file = create_contactless_device(session_path, zimt_device_parameters, block_layer_file=block_layer_file, cmd_pars = cmd_pars)
            if returncode != 0:
                return -1, f'Could not create a contactless device from {zimt_device_parameters}.'

    result = None
    try:
        # Run the ZimT simulation for a (Gaussian) light pulse. The signal is then calculated from the output.
        result, message = run_light_pulse_simu(zimt_device_parameters, session_path, t_max, t_scale, t_step, t_pulse, FWHM, 
                                               genProfile, spectrum_type, I, wavelength, run_mode, tVG_name, tj_name, log_name, 
                                               varFile, cmd_pars, turnoff_autoTidy, verbose, threadsafe,
                                               freq=freq, num_pulses=num_pulses, steps=steps, G_frac=G_frac, steps_FWHM=steps_FWHM,
                                               prepare_sandbox=prepare_sandbox, keep_tmp=keep_tmp)

        # 0: success, 2: auto stopped, 95: finished with some non-converged points, 97: timeout.
        # With a timeout, the tj file contains the results up to the moment the simulation was stopped (e.g. only part of the pulses),
        # so we still write these (partial) results to the output file.
        if result in [0, 2, 95, 97]:
            # Check if the file exists first
            if not os.path.isfile(tj_name):
                return -1, f'tj file not found: {tj_name}'

            if result == 97:
                message = str(message) + ' The output file only contains the results until the simulation was stopped, increase the timeout parameter (or use timeout = -1) to simulate the full experiment.'

            data_tj = pd.read_csv(tj_name, sep=r'\s+')
            # The first blocking layer of a contactless device is l1, so the layers of the original device are shifted by one
            df_signal = process_tj(data_tj, 1 if contactless_device else 0)
            write_time_trace(df_signal, output_file)
    finally:
        # Restore the simulation setup (if asked) and format the output files to remove the blocking layers and update the 
        # layer indices back to their original values. The setup is restored even when the run failed.
        if contactless_device and (format_output or clean_simulation_setup):
            process_output_contactless(session_path, zimt_device_parameters, 'zimt', format_output = format_output and result is not None, 
                                       clean_simulation_setup = clean_simulation_setup, tJ_file = tj_name, Var_file = varFile, 
                                       block_layer_file = block_layer_file, log_file = log_name)
            # Restore the exact original text (process_output_contactless rewrites the setup with its own formatting)
            if clean_simulation_setup and not threadsafe and original_setup_text is not None:
                with open(os.path.join(session_path, zimt_device_parameters), 'w', encoding='utf-8') as fp:
                    fp.write(original_setup_text)

    return result, message

def select_pulses(t, freq, t_pulse, pulse = -1):
    ''' Select one or several pulses of a pulse train in a time trace. Pulse n (starting from 1) covers the period from (n-1)/freq to n/freq 
    and is centred at t_pulse + (n-1)/freq.

    The number of pulses in the trace is the number of pulse centres (t_pulse + (n-1)/freq) within the simulated time range. 
    This can be smaller than the number of simulated pulses, as ZimT stops the simulation early when the state at the end of a pulse 
    no longer changes from pulse to pulse. If the simulation was interrupted (e.g. timeout), the last pulse can be incomplete.

    Parameters
    ----------
    t : array
        The time values of the trace in s
    freq : float
        The repetition frequency of the pulses in Hz
    t_pulse : float
        The center of the pulse within each period in s
    pulse : int or list of int, optional
        The pulse(s) to select, starting from 1 for the first pulse. Negative values count from the end of the trace,
        i.e. -1 is the last pulse, by default -1

    Returns
    -------
    int
        The number of pulses in the trace
    list of tuple
        For each selected pulse: (pulse index starting from 0, time relative to the start of its period (array), mask of its period (bool array)).
        The period includes both its start and end point, so all pulses have the same time grid.

    Raises
    ------
    ValueError
        If the trace ends before the center of the first pulse, or a pulse is not in the trace
    '''
    t = np.asarray(t)
    t_period = 1/freq

    # Tolerance to compare time values, as the time values in the file have a limited precision: half of the smallest time step
    dt = np.diff(t)
    tol = 0.5*dt[dt > 0].min() if np.any(dt > 0) else 0

    # Number of pulses in the trace: number of pulse centres t_pulse + n/freq (n = 0, 1, ...) within the simulated time range
    num_pulses = int(np.floor((t.max() - t_pulse + tol)*freq)) + 1
    if num_pulses < 1:
        raise ValueError(f'The output file ends at t = {t.max():.3e} s, before the center of the first pulse (t_pulse = {t_pulse:.3e} s).')

    pulses = [pulse] if np.isscalar(pulse) else list(pulse)

    selected = []
    for p in pulses:
        if p == 0 or abs(p) > num_pulses:
            raise ValueError(f'pulse must be between 1 and {num_pulses} or between -{num_pulses} and -1, as the file contains {num_pulses} pulse(s). Got {p}.')
        idx = p - 1 if p > 0 else num_pulses + p # Index starting from 0
        t_rel = t - idx*t_period # Time relative to the start of the period of this pulse
        mask = (t_rel > -tol) & (t_rel < t_period + tol)
        selected.append((idx, t_rel, mask))

    return num_pulses, selected

def time_unit_factor(t_unit = 's'):
    ''' Get the factor to convert a time in s to the unit used on the time axis of a plot

    Parameters
    ----------
    t_unit : string, optional
        The unit of the time axis, 's', 'ms', 'us' or 'ns', by default 's'

    Returns
    -------
    float
        The factor to multiply a time in s with
    string
        The label of the unit (e.g. 'µs')

    Raises
    ------
    ValueError
        If t_unit is not 's', 'ms', 'us' or 'ns'
    '''
    units = {'s': (1, 's'), 'ms': (1E3, 'ms'), 'us': (1E6, 'µs'), 'ns': (1E9, 'ns')}
    if t_unit not in units:
        raise ValueError(f"t_unit must be one of {list(units)}, got {t_unit}.")
    return units[t_unit]
