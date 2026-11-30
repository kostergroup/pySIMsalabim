"""Functions for general use"""
######### Package Imports #########################################################################

import os, re, subprocess, uuid, shutil, time
import pandas as pd
from subprocess import run, PIPE
from pySIMsalabim.utils.device_parameters import *

######### Function Definitions ####################################################################

def fatal_error_message(errorcode):
    """When a 'standard Pascal' fatal error occurs, add the standard error message

    Parameters
    ----------
    errorcode : int
        the error code

    Returns
    -------
    str
        The standard error message for the error code
    """
    message = ''
    if errorcode == 106:
        message = 'Invalid numeric format: Reported when a non-numeric value is read from a text file'
    elif errorcode == 200:
        message = 'Division by zero: The application attempted to divide a number by zero.'
    elif errorcode == 201:
        message = 'Range check error.'
    elif errorcode == 202:
        message = 'Stack overflow error: This error is only reported when stack checking is enabled.'
    elif errorcode == 205:
        message = 'Floating point overflow.'
    elif errorcode == 206:
        message = 'Floating point underflow.'
    else:
        message = 'A fatal error occured.'
    return message

def error_message(errorcode):
    """When a 'standard Pascal' fatal error occurs, add the standard error message to be used with parallel which does not read the 

    Parameters
    ----------
    errorcode : int
        the error code

    Returns
    -------
    str
        the error message

    """
    message = ''
    if errorcode >= 90 and errorcode < 100:
        message = 'Error '+str(errorcode) +': '
        if errorcode == 90:
            message += 'Device parameter file corrupted.'
        elif errorcode == 91:
            message += 'Invalid input (physics, or voltage in tVGFile too large).'
        elif errorcode == 92:
            message += 'Invalid input from command line.'
        elif errorcode == 93:
            message += 'Numerical failure.'
        elif errorcode == 94:
            message += 'Failed to converge, halt (FailureMode = 0).'
        elif errorcode == 95:
            message += ' Failed to converge at least 1 point, not halt (FailureMode != 0).'
        elif errorcode == 96:
            message += 'Missing input file.'
        elif errorcode == 97:
            message += 'Runtime exceeds limit set by timeout.'
        elif errorcode == 99:
            message += 'Programming error (i.e. not due to the user!).'
    elif errorcode > 100:
        message = 'Fatal error '+str(errorcode) +': '
        if errorcode == 106:
            message += 'Invalid numeric format: Reported when a non-numeric value is read from a text file.'
        elif errorcode == 200:
            message += 'Division by zero: The application attempted to divide a number by zero.'
        elif errorcode == 201:
            message += 'Range check error.'
        elif errorcode == 202:
            message += 'Stack overflow error: This error is only reported when stack checking is enabled.'
        elif errorcode == 205:
            message += 'Floating point overflow.'
        elif errorcode == 206:
            message += 'Floating point underflow.'
        elif errorcode == 666:
            message += 'Multiple simulations failed with different error codes during parallel execution.'
        else:
            message = 'Unknown error code '+str(errorcode) + ' occurred.'
    elif errorcode == 3:
        message = 'Warning-like exit.'
    else:
        message = 'Unknown error code '+str(errorcode) + ' occurred.'

    return message

def construct_cmd(sim_type, cmd_pars):
    """Construct a single string to use as command to run a SIMsalabim executable

    Parameters
    ----------
    sim_type : string
        Which program to run: simss or zimt
    cmd_pars : List
        List with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys. 
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file

    Returns
    -------
    string
        Constructed string to run as cmd
    """
    # Start with the executable name
    cmd_line = './' + sim_type

    # if system is 'Windows' use the .exe extension
    if os.name == 'nt':
        cmd_line = sim_type + '.exe'
    

    # Check whether a device parameters file has been defined
    for i in cmd_pars:
        # When specified, the device parameter file must be placed first, as is required by SIMsalabim
        if i['par'] == 'dev_par_file':
            if os.name == 'nt':
                # Add the device parameters file as " -dev_par_file "dev_par_file"
                args_single = ' "' + i['val']+ '"'
            else:
                args_single = ' ''' + i['val']+ ' '''
            cmd_line = cmd_line + args_single
            # After the dev_par_file key had been found once, stop the loop. If more than one dev_par_file is specified, the rest are ignored.
            break

    # Add the parameters
    for i in cmd_pars:
        if i['par'] != 'dev_par_file':
            # Add each parameter as " -par_name par_value"
            if os.name == 'nt': #add  "" to the parameter name if on Windows
                args_single = ' -"' + i['par'] + '" "' + i['val'] + '"'
            else:
                args_single = ' -' +i['par'] + ' ' + i['val']
            cmd_line = cmd_line + args_single
    
    return cmd_line

# Return codes of a successful run: finished normally (0), auto stopped (2), or finished with some non-converged points (95).
# Every other return code is a failure, including 3 (nothing simulated) and 97 (timeout).
SUCCESS_CODES = (0, 2, 95)

def result_message(returncode, stdout):
    """Build the message that describes the outcome of a SIMsalabim run.

    Parameters
    ----------
    returncode : int
        Return code of the simss/zimt process
    stdout : bytes
        Console output of the simss/zimt process

    Returns
    -------
    string
        Message describing the outcome of the run
    """
    # SIMsalabim prints the details of an error or of non-converged points after this line
    console_message = ''
    startMessage = False
    for line_console in stdout.decode('utf-8', errors='replace').split('\n'):
        if startMessage is True:
            # The actual error message. Since the error message can be multi-line, append each line.
            console_message = console_message + line_console + '\n'
        if 'Program will be terminated.' in line_console:
            # Last 'regular' line of the console output. The next line is from the error message.
            startMessage = True

    if returncode == 0:
        return 'Simulation complete. Output can be found in the Simulation results.'
    elif returncode == 2:
        return 'Simulation auto stopped. Output can be found in the Simulation results.'
    elif returncode == 95:
        return 'Simulation completed but raised errorcode: 95\n\n' + 'The simulation finished but at least 1 point did not converge. \n\n' + console_message
    elif returncode == 3:
        # When the program exits without running a simulation, e.g. in the case of the autotidy functionality.
        return 'Action completed'
    elif returncode >= 100:
        # A fatal (numerical) error occurred. Return errorcode and a standard error message.
        return 'Simulation raised an error with Errorcode: ' + str(returncode) + '\n\n' + fatal_error_message(returncode)
    else:
        return 'Simulation raised an error with Errorcode: ' + str(returncode) + '\n\n' + console_message

def run_simulation(sim_type, cmd_pars, session_path, run_mode = False, verbose = False):
    """Run the SIMsalabim simulation executable with the chosen device parameters.
        Return the complete result object of the process accompanied by a message with information,
        in case of both success and failure.

    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars : List
        List with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys.
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    run_mode : boolean
        True when called from a user interface (e.g. The Shell), False when called directly from a script or notebook. With True, a message describing the outcome of the run is returned and nothing is printed to the console
    verbose : boolean
        True if the console output of the simulation should be printed to the console

    Returns
    -------
    int
        Return code of the simulation process. 0, 2 and 95 (see SUCCESS_CODES) mean a successful run, other values are failures.
    string
        Return message to display on the UI, for both success and failed
    """
    # Construct the command to run the executable
    cmd_line = construct_cmd(sim_type, cmd_pars)

    if os.name == 'nt':
        result = run(cmd_line, cwd=session_path,stdout=PIPE, check=False, shell=True)
    else:
        result = run([cmd_line], cwd=session_path, stdout=PIPE, check=False, shell=True)

    if run_mode:
        message = result_message(result.returncode, result.stdout)
    else:
        if verbose:
            startMessage = False
            message = ''
            result_decode = result.stdout.decode('utf-8')
            for line_console in result_decode.split('\n'):
                if startMessage is True:
                    # The actual error message. Since the error message can be multi-line, append each line.
                    message = message + line_console + '\n'
                if 'Program will be terminated.' in line_console:
                    # Last 'regular' line of the console output. The next line is from the error message.
                    startMessage = True
            print(message)
        message = ''
    result = result.returncode
    return result, message

def load_device_parameters_retry(session_path, device_parameters, **kwargs):
    """Load the device parameters, retrying while the files are in use by another run (Windows only).

    Parameters
    ----------
    session_path : string
        Folder that contains the simulation setup and layer files
    device_parameters : string
        Name of the simulation setup file
    **kwargs : dict
        warning_timeout and exit_timeout (s) for the retries on Windows, by default 10 and 60

    Returns
    -------
    dict, List
        Device parameters and layers, as returned by load_device_parameters
    """
    if os.name != 'nt':
        try:
            return load_device_parameters(session_path, device_parameters, run_mode = False)
        except Exception as e:
            raise ValueError('Error loading device parameters check that all the input files are in the right directory. \n Error: {}'.format(e))

    warning_timeout = kwargs.get('warning_timeout', 10)
    exit_timeout = kwargs.get('exit_timeout', 60)
    t_wait = 0
    warned = False
    while True: # need this to be thread safe
        try:
            return load_device_parameters(session_path, device_parameters, run_mode = False)
        except Exception as e:
            time.sleep(0.002)
            t_wait = t_wait + 0.002
            if t_wait > warning_timeout and not warned:
                print('Warning: SIMsalabim is not responding, please check that all the input files are in the right directory')
                warned = True
            if t_wait > exit_timeout:
                raise ValueError('Error loading device parameters check that all the input files are in the right directory. \n Error: {}'.format(e))

def run_simulation_filesafe(sim_type, cmd_pars, session_path, run_mode = False, verbose = False, **kwargs):
    """Run the SIMsalabim simulation executable as a filesafe run: in its own sandbox, a temporary copy of the session folder.

    The simulation reads and writes only inside the sandbox, so concurrent runs cannot overwrite each other's input files
    and nothing in the session folder is touched while the simulation runs. The input files that are copied into the sandbox
    are determined from the effective parameters, i.e. the simulation setup and layer files with the overrides in cmd_pars applied.

    After the run, every output file that exists (JV, scPars, tJ, Var and log file) is copied to the path the caller asked for,
    whether the run succeeded or failed. The sandbox is deleted after a successful run (return code in SUCCESS_CODES) and kept
    after a failed one, so the inputs can be inspected.

    A filesafe run never writes the simulation setup or layer files in the session folder. Use distinct output file names
    (e.g. with a UUID) for runs that execute in parallel: outputs with the same name overwrite each other when they are copied back.

    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars : List
        List with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys.
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    run_mode : boolean
        True when called from a user interface (e.g. The Shell), False when called directly from a script or notebook. With True, a message describing the outcome of the run is returned and nothing is printed to the console
    verbose : boolean
        True if the console output of the simulation should be printed to the console
    **kwargs : dict
        keep_tmp : bool
            Keep the sandbox, also after a successful run, by default False
        prepare_sandbox : callable
            Function called as prepare_sandbox(sandbox, simulation_setup, cmd_pars) after the simulation setup and layer files
            have been copied into the sandbox. It may modify the files in the sandbox and must return the (updated) cmd_pars.
            Used for example to convert the device into a contactless device inside the sandbox only. By default None
        warning_timeout, exit_timeout : float
            Timeouts (s) for loading the device parameters on Windows, by default 10 and 60

    Returns
    -------
    result : int
        Return code of the simulation process. 0, 2 and 95 (see SUCCESS_CODES) mean a successful run, other values are failures.
    string
        Return message to display on the UI, for both success and failed
    """
    keep_tmp = kwargs.get('keep_tmp', False)
    prepare_sandbox = kwargs.get('prepare_sandbox', None)

    # get file setup from cmd_pars
    device_parameters = None
    for cmd_par in cmd_pars:
        if cmd_par['par'] == 'dev_par_file':
            device_parameters = cmd_par['val']
            break

    if device_parameters is None:
        raise ValueError('Device parameters file not found in the command parameters list.')

    # Create the sandbox
    tmp_folder = os.path.join(session_path, 'tmp_'+str(uuid.uuid4()))
    os.makedirs(tmp_folder, exist_ok=True)

    result = None
    try:
        # Copy the simulation setup, its layer files and the layer files set with an override into the sandbox
        make_thread_safe_file_copy(os.path.join(session_path, device_parameters), tmp_folder)
        device_parameters = os.path.basename(device_parameters)
        dev_par, layers = load_device_parameters_retry(session_path, device_parameters, **kwargs)
        for layer in layers[1:]:
            make_thread_safe_file_copy(os.path.join(session_path, layer[2]), tmp_folder)
        for cmd_par in cmd_pars:
            if re.fullmatch(r'l\d+', cmd_par['par']):
                make_thread_safe_file_copy(os.path.join(session_path, cmd_par['val']), tmp_folder)

        # copy the executable to the sandbox
        if os.name == 'nt':
            shutil.copy(os.path.join(session_path, sim_type+'.exe'), tmp_folder)
        else:
            shutil.copy(os.path.join(session_path, sim_type), tmp_folder)

        # Let the caller modify the inputs inside the sandbox only (e.g. contactless device)
        if prepare_sandbox is not None:
            cmd_pars = prepare_sandbox(tmp_folder, device_parameters, cmd_pars)

        # Determine the files the simulation will read and write from the effective parameters.
        # The setup and layer files are read from the sandbox (they may have been changed by prepare_sandbox),
        # the file names in them are still relative to the session folder.
        dev_par, layers = load_device_parameters_retry(tmp_folder, device_parameters, **kwargs)
        dev_par, layers = apply_overrides(dev_par, layers, device_parameters, cmd_pars, tmp_folder)

        res = store_file_names(dev_par, sim_type, device_parameters, layers, run_mode = False)
        optical_files, traps_int_files, traps_bulk_files = res[1], res[2], res[3]
        if sim_type == 'simss':
            expJV, varFile, logFile, JVFile, scParsFile = res[4], res[5], res[6], res[7], res[8]
            input_files = optical_files + traps_int_files + traps_bulk_files + [expJV]
            output_files = [varFile, logFile, JVFile, scParsFile]
        elif sim_type == 'zimt':
            tVGFile, varFile, logFile, tJFile = res[4], res[5], res[6], res[7]
            input_files = optical_files + traps_int_files + traps_bulk_files + [tVGFile]
            output_files = [varFile, logFile, tJFile]
        else:
            raise ValueError('Simulation type not recognized.')

        # A user supplied generation profile ('calc' and 'none' are keywords, not files)
        genProfile = get_par_from_dev_par(dev_par[device_parameters], 'genProfile')
        if genProfile is not None and genProfile[2].lower() not in ['calc', 'none']:
            input_files.append(genProfile[2])

        # Copy the input files into the sandbox
        for file in input_files:
            if file is None or file.lower() == 'none' or file == '':
                continue
            make_thread_safe_file_copy(os.path.join(session_path, file), tmp_folder)

        # Strip the paths from the file names in the setup and layer files in the sandbox, so that they point to the sandbox copies
        make_basename_input_files(os.path.join(tmp_folder, device_parameters))
        for file in set(layer[2] for layer in layers[1:]):
            make_basename_input_files(os.path.join(tmp_folder, os.path.basename(file)))

        # Construct the command to run the executable. All file names, including the output files, point to the sandbox.
        cmd_pars = make_basename_file_cmd_pars(cmd_pars, except_output_files = False)
        cmd_line = construct_cmd(sim_type, cmd_pars)

        # Run the simulation
        if os.name == 'nt':
            proc = run(cmd_line, cwd=tmp_folder, stdout=PIPE, check=False, shell=True)
        else:
            proc = run([cmd_line], cwd=tmp_folder, stdout=PIPE, check=False, shell=True)
        result = proc.returncode
        message = result_message(result, proc.stdout)
        if verbose:
            print(proc.stdout.decode('utf-8', errors='replace'))

        # Copy every output file that exists to the path the caller asked for, whether the run succeeded or not
        for file in output_files:
            if file is None or file.lower() == 'none' or file == '':
                continue
            sandbox_file = os.path.join(tmp_folder, os.path.basename(file))
            if os.path.isfile(sandbox_file):
                make_thread_safe_file_copy(sandbox_file, os.path.dirname(os.path.join(session_path, file)))
    finally:
        # Delete the sandbox after a successful run, keep it after a failure (or when asked) so the inputs can be inspected
        if result in SUCCESS_CODES and not keep_tmp:
            shutil.rmtree(tmp_folder, ignore_errors=True)

    return result, message


def make_thread_safe_file_copy(file, destination, timeout = 60):
    """Copy a file to a folder (e.g. into or out of the sandbox of a filesafe run), waiting while the file is in use.

    Parameters
    ----------
    file : string
        File path of the file to copy
    destination : string
        File path of the destination folder
    timeout : float, optional
        Maximum time (s) to keep retrying when the file is in use, by default 60

    Raises
    ------
    FileNotFoundError
        If the file to copy does not exist
    TimeoutError
        If the file could not be copied within timeout seconds
    """
    
    # check temp folder exists if not create it
    if not os.path.exists(destination):
        os.makedirs(destination)

    # A missing file will not appear by waiting, so fail immediately instead of retrying forever
    if not os.path.isfile(file):
        raise FileNotFoundError(f'Cannot copy {file} to {destination}: file not found. Check that all the input files are in the right directory.')

    # tries to open the file, if it is in use it will wait until it is not (up to timeout seconds)
    t_start = time.time()
    while True:

        # copy the file to the temp folder
        try:
            shutil.copy(file, destination)
            break
        except Exception as e:
            if time.time() - t_start > timeout:
                raise TimeoutError(f'Could not copy {file} to {destination} within {timeout} s. Error: {e}')

        # add 2ms delay to prevent high CPU usage
        time.sleep(0.002)
