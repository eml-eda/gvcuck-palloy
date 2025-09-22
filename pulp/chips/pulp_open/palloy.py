#
# Copyright (C) 2020 ETH Zurich and University of Bologna
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import json
import gvsoc.systree as st
from pulp.chips.pulp_open.pulp_open import Pulp_open
from devices.hyperbus.hyperflash import Hyperflash
from devices.spiflash.spiflash import Spiflash
from devices.spiflash.atxp032 import Atxp032
from devices.hyperbus.hyperram import Hyperram
from devices.testbench.testbench import Testbench
from devices.uart.uart_checker import Uart_checker
import gvsoc.runner
from gapylib.chips.pulp.flash import *

def update_cluster_config(cluster_config_file: str="pulp/chips/pulp_open/cluster.json", cores_per_cluster: int=8, l1_size_kb: int=64):
    try:
        with open(cluster_config_file, 'r') as f:
            config = json.load(f)
            # Update num cores, +1 due to the control core
            config["nb_pe"] = cores_per_cluster + 1
            # Update L1 size
            config["l1"]["mapping"]["size"] = l1_size_kb * 1024

            new_cluster_config_file = cluster_config_file[:-5] + "_tmp.json"
            with open(new_cluster_config_file, 'w') as f:
                json.dump(config, f, indent=4)
            return new_cluster_config_file
    except Exception as e:
        print(f"Error updating cluster config: {e}")
        return cluster_config_file

def update_soc_config(soc_config_file: str="pulp/chips/pulp_open/soc.json", l2_size_kb: int=512, l2_num_banks: int=4):
    try:
        with open(soc_config_file, 'r') as f:
            config = json.load(f)
            config["l2"]["size"] = l2_size_kb * 1024
            config["l2"]["shared"]["mapping"]["size"] = (l2_size_kb * 1024) - (0x00008000 * 2) # 2 banks of 32kB for L2 priv
            config["l2"]["shared"]["nb_banks"] = l2_num_banks

            new_soc_config_file = soc_config_file[:-5] + "_tmp.json"
            with open(new_soc_config_file, 'w') as f:
                json.dump(config, f, indent=4)
            return new_soc_config_file
    except Exception as e:
        print(f"Error updating soc config: {e}")
        return soc_config_file
    

class Palloy(st.Component):

    def __init__(self, parent, name, parser, options, use_ddr=False):

        super(Palloy, self).__init__(parent, name, options=options)

        rom_kb = 8 * 1024
        ram_kb = 8 * 1024
        flash_kb = 64 * 1024
        soc_config_file = 'pulp/chips/pulp_open/soc.json'
        cluster_config_file = 'pulp/chips/pulp_open/cluster.json'

        if parser is not None:
            [args, unknown] = parser.parse_known_args()
            kwargs=dict()
            arg_name=None
            for unkw in unknown:
                if unkw.startswith("--"):
                    if arg_name is not None:
                        kwargs[arg_name]=True
                    arg_name=unkw[2:]
                elif arg_name is not None:
                    kwargs[arg_name]=unkw if not unkw.isnumeric() else int(unkw)
                    arg_name=None
            breakpoint()
            ram_kb = kwargs.get("ram_kb", 8 * 1024)
            cores_per_cluster = kwargs.get("cores_per_cluster", 8)
            num_clusters = kwargs.get("num_clusters", 1)
            flash_kb = kwargs.get("flash_kb", 64 * 1024)
            rom_kb = kwargs.get("rom_kb", 8 * 1024)
            l1_size_kb = kwargs.get("l1_size_kb", 64)
            l2_size_kb = kwargs.get("l2_size_kb", 512)
            l2_num_banks = kwargs.get("l2_num_banks", 4)
            cluster_config_file = update_cluster_config(cluster_config_file, cores_per_cluster, l1_size_kb)
            soc_config_file = update_soc_config(soc_config_file, l2_size_kb, l2_num_banks)


        # Pulp
        pulp = Pulp_open(
            self, 'chip', parser, use_ddr=use_ddr,
            soc_config_file=soc_config_file,
            cluster_config_file=cluster_config_file,
        )

        # Flash
        hyperflash = Hyperflash(self, 'hyperflash', size=flash_kb*1024)
        hyperram = Hyperram(self, 'ram', size=ram_kb*1024)

        self.register_flash(
            DefaultFlashRomV2(self, 'hyperflash', image_name=hyperflash.get_image_path(),
                flash_attributes={
                    "flash_type": 'hyper'
                },
                size=rom_kb*1024
            ))

        self.bind(pulp, 'hyper0_cs1_data', hyperflash, 'input')

        self.bind(pulp, 'hyper0_cs0_data', hyperram, 'input')

        uart_checker = Uart_checker(self, 'uart_checker')
        self.bind(pulp, 'uart0', uart_checker, 'input')



class PalloyDDR(Palloy):

    def __init__(self, parent, name, parser, options):
        super().__init__(parent, name, parser, options, use_ddr=True)
