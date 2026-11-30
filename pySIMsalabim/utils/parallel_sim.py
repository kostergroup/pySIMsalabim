"""Functions for general use"""
######### Package Imports #########################################################################

import os, zipfile, subprocess, uuid, shutil, threading, queue
import pandas as pd
from subprocess import run, PIPE
from functools import partial
from threading import Thread
from pySIMsalabim.utils.general import *
from pySIMsalabim.utils.device_parameters import *
if os.name == 'nt':
    from pySIMsalabim.aux_funcs.PathChecksWin import convert_to_long_path

######### Function Definitions ####################################################################
def parallel_error_message(errorcode):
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
            message = 'Floating point underflow.'
        else:
            message = 'Unknown error code '+str(errorcode) + ' occurred.'

    else:
        message = 'Unknown error code '+str(errorcode) + ' occurred.'

    return message

def combined_return_code(return_code_list):
    """Combine the return codes of several simulations into one return code.

    Parameters
    ----------
    return_code_list : List
        Return codes of the simulations

    Returns
    -------
    int
        0 if all simulations succeeded (return codes in SUCCESS_CODES), 95 if they all succeeded but at least one had 
        points that did not converge, the return code of the failed simulations if they all failed with the same code, 
        or 666 if they failed with different codes
    """
    failed = set(code for code in return_code_list if code not in SUCCESS_CODES)
    if len(failed) == 0:
        return 95 if 95 in return_code_list else 0
    elif len(failed) == 1:
        return failed.pop()
    else:
        print(f"Multiple different errors occurred during the parallel simulations: {failed}. Returning error code 666.")
        return 666

def run_messages(return_code_list, cmd_pars_list, session_path, messages=None):
    """Get a message describing the outcome of each simulation of a parallel run.

    Parameters
    ----------
    return_code_list : List
        Return codes of the simulations, in the same order as cmd_pars_list
    cmd_pars_list : List
        List of list with the command line parameters of each simulation
    session_path : string
        Path to the session folder
    messages : List, optional
        Messages already available for the simulations (e.g. from their console output); an empty message is replaced, by default None

    Returns
    -------
    List
        One message per simulation. For a failed simulation, the error message is read from its own log file when possible.
    """
    message_list = []
    for idx, code in enumerate(return_code_list):
        message = messages[idx] if messages is not None else ''
        if message == '' and code not in SUCCESS_CODES:
            # Read the error message from the log file of this simulation, after the line 'Program will be terminated.'
            logFile = next((c['val'] for c in cmd_pars_list[idx] if c['par'] == 'logFile'), None)
            if logFile is not None and os.path.isfile(os.path.join(session_path, logFile)):
                log_message, startMessage = '', False
                with open(os.path.join(session_path, logFile), 'r', encoding='utf-8', errors='replace') as f:
                    for line_console in f:
                        if startMessage:
                            log_message = log_message + line_console
                        if 'Program will be terminated.' in line_console:
                            startMessage = True
                if log_message != '':
                    message = 'Simulation raised an error with Errorcode: ' + str(code) + '\n\n' + log_message
        if message == '':
            message = result_message(code, b'')
            if message.startswith('Simulation raised an error') and code < 100:
                # No console output or log file: add the standard explanation of the error code
                message = message + parallel_error_message(code)
        message_list.append(message)
    return message_list

def run_simulation_parallel(sim_type, cmd_pars_list, session_path, max_jobs = max(1,os.cpu_count()-1), verbose=False, **kwargs):
    """Run the SIMsalabim simulation executable with the chosen device parameters.  
    Select the correct function to run the simulation in parallel based on the operating system.

    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars_list : List
        List of list with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys. 
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    max_jobs : int
        Maximum number of parallel jobs to run. Default is the number of CPU cores - 1
    verbose : bool
        If True, print the output of the simulation to the console
    **kwargs : dict
        Additional keyword arguments:

        - force_multithreading : bool, use Python multithreading instead of GNU parallel on Linux, by default False
        - return_messages : bool, also return a message for each simulation, by default False

    Returns
    -------
    List
        List of return codes, one for each simulation, in the same order as cmd_pars_list
    List
        Only with return_messages = True: list of messages, one for each simulation, in the same order as cmd_pars_list

    """
    force_multithreading = kwargs.get('force_multithreading', False)
    return_messages = kwargs.get('return_messages', False)

    if os.name == 'nt':
        # Windows
        result, msg_list, return_code_list = run_simulation_multithreaded_windows(sim_type, cmd_pars_list, session_path, max_jobs, verbose)
    else:
        # Linux
        if shutil.which('parallel') is not None and not force_multithreading:
            result, msg_list, return_code_list  = run_simulation_GNU_parallel(sim_type, cmd_pars_list, session_path, max_jobs, verbose)
        else:
            result, msg_list, return_code_list = run_simulation_multithreaded_linux(sim_type, cmd_pars_list, session_path, max_jobs, verbose)

    if return_messages:
        return return_code_list, msg_list
    return return_code_list

def run_simulation_GNU_parallel(sim_type, cmd_pars_list, session_path, max_jobs = max(1,os.cpu_count()-1),verbose=False):
    """Run the SIMsalabim simulation executable with the chosen device parameters.  
        The simulation is run in parallel using the GNU Parallel program. (https://www.gnu.org/software/parallel/).
        If this command is used please cite:
        Tange, O. (2021, August 22). GNU Parallel 20210822 ('Kabul').
        Zenodo. https://doi.org/10.5281/zenodo.5233953

        To Install GNU Parallel on linux: (not available on Windows)
        sudo apt-get update
        sudo apt-get install parallel
        
        or try to run the install_GNU_parallel_Linux() function from the install module.
        import pySIMsalabim.install as install
        install.install_GNU_parallel_Linux()

        Return the complete result object of the process accompanied by a message with information, 
        in case of both success and failure.

    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars_list : List
        List of list with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys. 
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    max_jobs : int
        Maximum number of parallel jobs to run. Default is the number of CPU cores - 1
    verbose : bool
        If True, print the output of the simulation to the console

    Returns
    -------
    CompletedProcess
        Output object of with returncode and console output of the GNU parallel process
    List
        List of messages, one for each simulation, in the same order as cmd_pars_list
    List
        List of return codes, one for each simulation, in the same order as cmd_pars_list
    """
    # Construct the command to run the executable
    cmd_line_list = []
    for cmd_pars in cmd_pars_list:
        cmd_line = construct_cmd(sim_type, cmd_pars)
        cmd_line_list.append(cmd_line)
    
   
    # Construct the file and command to run the GNU parallel
    uuid_str = str(uuid.uuid4())
    filename = 'Str4Parallel_'+uuid_str+'.txt'
    log_file = os.path.join(session_path,'logjob_'+uuid_str+ '.dat')

    with open(os.path.join(session_path,filename),'w') as tempfilepar:
        for cmd_line in cmd_line_list:
            tempfilepar.write(cmd_line+'\n')

    cmd_parallel = 'parallel --joblog '+ log_file +' --jobs '+str(int(max_jobs))+' -a '+os.path.join(session_path,filename)
    
    result = run([cmd_parallel], cwd=session_path,stdout=PIPE, check=False, shell=True)

    # The joblog lists the jobs in the order they finished, Seq is their position in the input file
    log = pd.read_csv(log_file, sep='\t',usecols=['Seq','Exitval'],on_bad_lines='skip').sort_values('Seq')
    return_code_list = [int(val) for val in log['Exitval']]
    for idx, val in enumerate(return_code_list):
        if val == 217:
            print(cmd_line_list[idx])
    msg_list = run_messages(return_code_list, cmd_pars_list, session_path)

    # remove the temporary files
    os.remove(os.path.join(session_path,filename))
    os.remove(log_file)

    return result, msg_list, return_code_list

def run_simulation_multithreaded_windows(sim_type,cmd_pars_list,session_path,max_jobs=max(1,os.cpu_count()-1),verbose=False):
    """Run simulations in parallel on max_jobs number of threads.  
    This procedure should work on Windows and Linux but it is not as efficient as GNU parallel on Linux.
    Yet, it is the only way to run simulations in parallel on Windows. Each simulation is a filesafe run (see run_simulation_filesafe): 
    it runs in its own sandbox, so two simulations cannot write to the same file at the same time.


    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars_list : List
        List of list with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys. 
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    max_jobs : int
        Maximum number of parallel jobs to run. Default is the number of CPU cores - 1
    verbose : bool
        If True, print the output of the simulation to the console
    
    Returns
    -------
    int
        Combined return code of the simulations, see combined_return_code
    List
        List of messages, one for each simulation, in the same order as cmd_pars_list
    List
        List of return codes, one for each simulation, in the same order as cmd_pars_list

    """
    
    lock = threading.Lock()    # Create a lock   
    semaphore = threading.Semaphore(max_jobs)  # Create a semaphore

    # Create a queue to communicate with the worker threads
    q = queue.Queue()
    results = {} # Return code and message of each task, by task index (filled by the workers)

    # Start worker threads
    threads = []
    for i in range(len(cmd_pars_list)):
        t = CustomThread(target=partial(worker_windows,q=q,lock=lock,tmp_folder=None,semaphore=semaphore,verbose=verbose,results=results))
        t.start()
        threads.append(t)

    # Add tasks to the queue
    for idx, (code_name, cmd_pars) in enumerate(zip([sim_type] * len(cmd_pars_list), cmd_pars_list)):
        q.put((code_name, cmd_pars, None, session_path, idx))

    # Wait for all tasks to be finished
    q.join()
    
    # Stop workers
    for i in range(len(cmd_pars_list)):
        q.put(None)
    
    result_list = []
    for t in threads:
        result_list.append(t.join())
     

    # The results are stored per task index, so they are in the same order as cmd_pars_list
    return_code_list = [results[idx][0] for idx in range(len(cmd_pars_list))]
    message_list = run_messages(return_code_list, cmd_pars_list, session_path, [results[idx][1] for idx in range(len(cmd_pars_list))])
    result = combined_return_code(return_code_list)
    return result, message_list, return_code_list

def worker_windows(q,lock,tmp_folder,semaphore,verbose=False,results=None):
    """Worker function that runs each simulation as a filesafe run (see run_simulation_filesafe), i.e. in its own sandbox. 

    Parameters
    ----------
    q : queue
        Queue to communicate with the main thread
    lock : threading.Lock
        Not used anymore (each simulation runs in its own sandbox), kept for backward compatibility
    tmp_folder : string
        Not used anymore (each simulation runs in its own sandbox), kept for backward compatibility
    semaphore : threading.Semaphore
        Semaphore to limit the number of parallel jobs
    verbose : bool
        If True, print the output of the simulation to the console
    results : dict, optional
        Dictionary in which the return code and message of each task are stored under the index of the task, by default None

    Returns
    -------
    int
        Return code of the last simulation run by this worker (None if it ran none)
    str
        Message describing the outcome of that simulation

    """
    result, message = None, '' # Returned when this worker gets no task
    while True:
        # Get task from the queue
        task = q.get()
        if task is None:
            break

        # Unpack task
        sim_type, cmd_pars, path, session_path, idx = task

        # Acquire semaphore
        semaphore.acquire()
        try:
            # Run the simulation as a filesafe run: in its own sandbox, with the inputs determined from the effective 
            # parameters and the outputs copied back to the session folder (see run_simulation_filesafe)
            result, message = run_simulation_filesafe(sim_type, cmd_pars, session_path, run_mode = False, verbose = verbose)
        finally:
            # Release semaphore
            semaphore.release()

        # Store the result of this task (a worker can run several tasks)
        if results is not None:
            results[idx] = (result, message)

        # Notify the queue that the task is done
        q.task_done()

    return result, message

def worker_linux(q,lock,semaphore,verbose=False,results=None):
    """Worker function that runs the simulation in a temporary folder and moves the output files to the original folder. 

    Parameters
    ----------
    q : queue
        Queue to communicate with the main thread
    lock : threading.Lock
        Lock to prevent multiple threads from writing to the same file at the same time
    semaphore : threading.Semaphore
        Semaphore to limit the number of parallel jobs
    verbose : bool
        If True, print the output of the simulation to the console
    results : dict, optional
        Dictionary in which the return code and message of each task are stored under the index of the task, by default None

    Returns
    -------
    int
        Return code of the last simulation run by this worker
    str
        Message describing the outcome of that simulation

    """
    while True:
        # Get task from the queue
        task = q.get()
        if task is None:
            break
        
        # Unpack task
        sim_type, cmd_pars, session_path, idx = task

        # Acquire semaphore
        semaphore.acquire()

        # run_simulation prints the console output itself when verbose is True
        result, message = run_simulation(sim_type, cmd_pars, session_path, run_mode = False, verbose=verbose)

        # Release semaphore
        semaphore.release()

        # Store the result of this task
        if results is not None:
            results[idx] = (result, message)

        # Notify the queue that the task is done
        q.task_done()

        return result, message

def run_simulation_multithreaded_linux(sim_type,cmd_pars_list,session_path,max_jobs=max(1,os.cpu_count()-1),verbose=False):
    """Run simulations in parallel on max_jobs number of threads.  
    Used on Linux when GNU parallel is not available (or with force_multithreading). The simulations run directly in the session 
    folder (see run_simulation), so they must use different output file names.


    Parameters
    ----------
    sim_type : string
        Which type of simulation to run: simss or zimt
    cmd_pars_list : List
        List of list with parameters to add to the simss/zimt cmd line. Each parameter is a dict with par,val keys. 
        Note: when relevant the first entry must be the deviceparameters file with a key: dev_par_file
    session_path : string
        Path to the session folder, which contains the simss or zimt executable and the input files
    max_jobs : int
        Maximum number of parallel jobs to run. Default is the number of CPU cores - 1
    verbose : bool
        If True, print the output of the simulation to the console
    
    Returns
    -------
    int
        Combined return code of the simulations, see combined_return_code
    List
        List of messages, one for each simulation, in the same order as cmd_pars_list
    List
        List of return codes, one for each simulation, in the same order as cmd_pars_list

    """
 
    lock = threading.Lock()    # Create a lock   
    semaphore = threading.Semaphore(max_jobs)  # Create a semaphore

    # Create a queue to communicate with the worker threads
    q = queue.Queue()
    results = {} # Return code and message of each task, by task index (filled by the workers)

    # Start worker threads
    threads = []
    for i in range(len(cmd_pars_list)):
        t = CustomThread(target=partial(worker_linux,q=q,lock=lock,semaphore=semaphore,verbose=verbose,results=results))
        t.start()
        threads.append(t)

    # Add tasks to the queue
    for idx, (code_name, cmd_pars) in enumerate(zip([sim_type] * len(cmd_pars_list), cmd_pars_list)):
        q.put((code_name, cmd_pars, session_path, idx))

    # Wait for all tasks to be finished
    q.join()

    # Stop workers
    for i in range(len(cmd_pars_list)):
        q.put(None)

    result_list = []
    for t in threads:
        result_list.append(t.join())
    # The results are stored per task index, so they are in the same order as cmd_pars_list
    return_code_list = [results[idx][0] for idx in range(len(cmd_pars_list))]
    message_list = run_messages(return_code_list, cmd_pars_list, session_path, [results[idx][1] for idx in range(len(cmd_pars_list))])
    result = combined_return_code(return_code_list)
    return result, message_list, return_code_list
    # return result_list

# Custom thread class to return the result of the thread
class CustomThread(Thread):
    def __init__(self, group=None, target=None, name=None,
                 args=(), kwargs={}, Verbose=None):
        Thread.__init__(self, group, target, name, args, kwargs)
        self._return = None
 
    def run(self):
        if self._target is not None:
            self._return = self._target(*self._args, **self._kwargs)
             
    def join(self, *args):
        Thread.join(self, *args)
        return self._return












