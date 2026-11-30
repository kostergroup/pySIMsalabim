""" Test the trSPV module of pySIMsalabim """

######### Package Imports #########################################################################
import os, sys, uuid
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
try :
    import pySIMsalabim as sim
except ImportError:
    # Add the parent directory to the system path
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
    import pySIMsalabim as sim
from pySIMsalabim.experiments.trSPV import *
from pySIMsalabim.utils.general import SUCCESS_CODES
import pySIMsalabim.aux_funcs.light_pulse as lp

######### Helper Functions #######################################################################
SETUP = 'simulation_setup_trSPV_test.txt' # mica / perovskite / HTL, see sim_inputs/default/ZimT
GEN_PROFILE = 'gen_profile_trSPV.txt' # genProfile of the setup, written by write_gen_profile
FWHM = 1E-10 # FWHM of the pulse [s]
T_PULSE = 1E-9 # Center of the pulse [s]

def get_paths():
    """ Get the session path and the simulation setup of the trSPV tests

    Returns
    -------
    string
        The session path (SIMsalabim/ZimT)
    string
        The path of the simulation setup file
    """
    if os.path.exists('SIMsalabim'):
        cwd = os.path.abspath('.')
    else:
        cwd = os.path.abspath('../..')
    session_path = os.path.join(cwd, 'SIMsalabim','ZimT')
    return session_path, os.path.join(session_path, SETUP)

def write_gen_profile(session_path, zimt_device_parameters, Phi = 2.2E16, alpha = 2E7):
    """ Write the generation profile of the trSPV notebook: Beer-Lambert absorption in the perovskite (layer 2),
    no generation in the mica (layer 1) and the HTL (layer 3), at the peak of a Gaussian pulse with FWHM FWHM

    Parameters
    ----------
    session_path : string
        The session path
    zimt_device_parameters : string
        The simulation setup file
    Phi : float, optional
        The photon flux in photons/m^2/pulse, by default 2.2E16
    alpha : float, optional
        The absorption coefficient of the perovskite in m^-1, by default 2E7
    """
    dev_par, layers = sim.load_device_parameters(session_path, zimt_device_parameters)
    L_mica, L_pero, L_HTL = [float(sim.ReadParameterFile(os.path.join(session_path, layer[2]))['L']) for layer in layers[1:]]

    sigma = FWHM / (2 * np.sqrt(2 * np.log(2)))
    I_t = sigma * np.sqrt(2 * np.pi) # Integral of the normalised Gaussian pulse over time
    x_pero = np.linspace(0, L_pero, 1000)
    G_pero = Phi * alpha * np.exp(-alpha * x_pero) / I_t
    x = np.concatenate((np.linspace(0, L_mica, 20), x_pero + L_mica, np.linspace(0, L_HTL, 20) + L_mica + L_pero))
    G = np.concatenate((np.zeros(20), G_pero, np.zeros(20)))
    pd.DataFrame({'x': x, 'G_ehp': G}).to_csv(os.path.join(session_path, GEN_PROFILE), index=False, sep=' ', float_format='%.4e')

def clean_up(session_path):
    """ Remove the output of the trSPV tests and the generation profile

    Parameters
    ----------
    session_path : string
        The session path
    """
    sim.clean_all_output(session_path)
    sim.clean_up_output('trSPV',session_path)
    sim.delete_folders('tmp',session_path)
    if os.path.exists(os.path.join(session_path, GEN_PROFILE)):
        os.remove(os.path.join(session_path, GEN_PROFILE))

######### Test Functions #########################################################################
def test_run_trSPV_simu():
    """ Test the run_trSPV_simu function for a single pulse, with the trPL of the perovskite """
    session_path, zimt_device_parameters = get_paths()
    try:
        write_gen_profile(session_path, zimt_device_parameters)

        # trSPV over the perovskite and the HTL (layers 2 to 3), trPL of the perovskite
        ret, mess = run_trSPV_simu(zimt_device_parameters, session_path, 2, 3, 1E-5, 'log', 1E-11, T_PULSE, FWHM, genProfile = GEN_PROFILE,
                                   surface = 'left', lyr_idx_PL = 2, output_file = 'trSPV.dat', tj_name = 'tj.dat')
        assert ret in SUCCESS_CODES, f'trSPV simulation failed: {ret} {mess}'

        data = pd.read_csv(os.path.join(session_path, 'trSPV.dat'), sep=r'\s+')
        assert list(data.columns) == ['t', 'trSPV', 'trPL'], f'Unexpected columns in the trSPV output: {list(data.columns)}'
        assert data['trSPV'].iloc[0] == 0, 'The trSPV must be 0 at t = 0'
        assert data['trSPV'].abs().max() > 0, 'The trSPV signal is zero'
    finally:
        clean_up(session_path)

def test_run_trSPV_simu_pulse_train():
    """ Test the run_trSPV_simu function with a train of pulses (num_pulses and freq) """
    session_path, zimt_device_parameters = get_paths()
    try:
        write_gen_profile(session_path, zimt_device_parameters)

        # t_max and t_step are ignored when num_pulses is not None
        freq = 1E3
        ret, mess = run_trSPV_simu(zimt_device_parameters, session_path, 2, 3, None, 'log', None, T_PULSE, FWHM, genProfile = GEN_PROFILE,
                                   lyr_idx_PL = 2, freq = freq, num_pulses = 3, steps = 250, output_file = 'trSPV.dat', tj_name = 'tj.dat')
        assert ret in SUCCESS_CODES, f'trSPV pulse train simulation failed: {ret} {mess}'

        data = pd.read_csv(os.path.join(session_path, 'trSPV.dat'), sep=r'\s+')
        num_pulses, selected = lp.select_pulses(data['t'].values, freq, T_PULSE, pulse = [1, -1])
        assert num_pulses >= 1, 'No pulse found in the trSPV output'
    finally:
        clean_up(session_path)

def test_trSPV_parallel():
    """ Test filesafe trSPV runs in parallel on the same setup """
    session_path, zimt_device_parameters = get_paths()
    try:
        write_gen_profile(session_path, zimt_device_parameters)

        def run(T, ID): # function to run the trSPV simulation in parallel
            cmd_pars = [{'par': 'T', 'val': str(T)}]
            ret, mess = run_trSPV_simu(zimt_device_parameters, session_path, 2, 3, 1E-5, 'log', 1E-11, T_PULSE, FWHM, genProfile = GEN_PROFILE,
                                       output_file = 'trSPV.dat', tj_name = 'tj.dat', UUID = ID, threadsafe = True, cmd_pars = cmd_pars) # parallel runs on the same setup must be filesafe runs
            return ret

        T_list = [295, 310]
        ID_list = [str(uuid.uuid4()) for i in range(len(T_list))] # T does not depend on the layers

        rets = Parallel(n_jobs=min(len(T_list),10))(delayed(run)(T,ID) for T,ID in zip(T_list,ID_list))

        assert all(ret in SUCCESS_CODES for ret in rets), f'trSPV parallel simulations failed with return codes {rets}'
        for ID in ID_list:
            assert os.path.isfile(os.path.join(session_path, f'trSPV_{ID}.dat')), f'Output file of run {ID} not found'
    finally:
        clean_up(session_path)


if __name__ == '__main__':
    from sim_inputs_setup import prepare_test_inputs, cleanup_test_inputs
    prepare_test_inputs()
    try:
        test_run_trSPV_simu()
        test_run_trSPV_simu_pulse_train()
        test_trSPV_parallel()
        print('All trSPV tests passed')
    finally:
        cleanup_test_inputs()
