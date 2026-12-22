# Project Overview

This project aims to classify the synthesis tool used to generate a digital design's netlist, solely based on the characteristics of the blind, flattened netlist itself.

The paper title is "RESynth: Reverse Engineering Netlists for Logic Synthesis Tool Identification." It is submitted for consideration in TIFS. A preprint of the work is available and can be cited as follows:

```
@misc{xu2026resynthreverseengineeringnetlists,
      title={RESynth: Reverse Engineering Netlists for Logic Synthesis Tool Identification}, 
      author={Kevin Xu and Maxwell Guo and Majd Almudhry and Justin Park and Samuel Pagliarini},
      year={2026},
      eprint={2612.34742},
      archivePrefix={arXiv},
      primaryClass={cs.CR},
      url={https://arxiv.org/abs/2612.34742}, 
}
```

## Directory Hierarchy

Explanations of the folder contents, the data's locations, and instructions for replicating the experiments.

### blinded_netlists

Primary dataset used in training and testing, for the GNN and HD methods. This folder essentially holds the same contents as "netlists," but with the instance and net names replaced after calling the blind_netlist.py script. README in this folder contains a detailed description of the gate count, flip-flop count, and area of the netlists in a folder.

### blinding_tool

Contains the netlist blinding tool, some necessary ASAP7 libraries, and our heavily modified version of the open-sourced utility Fsed. README in this folder contains instructions for running the netlist blinding script. 

### designs

Dataset of RTL designs. The source files for synthesis.

### innovus

Scripts for running the GNN and HD models. Primary folder used in experimentation. Also contains the hypervector data.

### insight

Netlists for the synthesis tool explanation and cross-library experiments.

### gnn

Scripts for converting the netlists to GNN graph data objects, and then training the GNN model on the resulting dataset. These may conceivably be run on a local machine, but we recommend executing the updated versions of the scripts in **innovus**.

### libs

Cell libraries used in synthesis (only ASAP7 files). 

### run

Folder where the synthesis script runs itself. 

### simple_designs

RTL for the synthesis tool explanation and cross-library experiments.

### tool

Deprecated scripts for running the GNN and HD models. A more detailed set of instructions may be found in the README within the folder. 


## Design Sources

The following table lists the unique designs and their original source URLs.

| Design Name | Source URL |
|-------------|------------|
| EF_AES | [https://github.com/efabless/EF_AES](https://github.com/efabless/EF_AES) |
| EF_TCC32 | [https://github.com/efabless/EF_TCC32](https://github.com/efabless/EF_TCC32) |
| Next186_CPU | [https://github.com/freecores/next186](https://github.com/freecores/next186) |
| PIC16C5x | [https://github.com/MorrisMA/PIC16C5x](https://github.com/MorrisMA/PIC16C5x) |
| RS_dec | [https://opencores.org/projects/reed_solomon_decoder](https://opencores.org/projects/reed_solomon_decoder) |
| Top_PipelinedCipher | [https://github.com/freecores/aes-128_pipelined_encryption](https://github.com/freecores/aes-128_pipelined_encryption) |
| ae18_core | [https://github.com/freecores/ae18/tree/master](https://github.com/freecores/ae18/tree/master) |
| aes | Course material as reference |
| aes_128 | [https://github.com/freecores/tiny_aes](https://github.com/freecores/tiny_aes) |
| aes_192 | [https://github.com/freecores/tiny_aes](https://github.com/freecores/tiny_aes) |
| aes_256 | [https://github.com/freecores/tiny_aes](https://github.com/freecores/tiny_aes) |
| aes_cypher | [https://github.com/freecores/aes_core](https://github.com/freecores/aes_core) |
| ahb2wb | [https://github.com/freecores/ahb2wishbone](https://github.com/freecores/ahb2wishbone) |
| ahb_arbiter | [https://github.com/freecores/ahb_arbiter](https://github.com/freecores/ahb_arbiter) |
| altor32_cpu_lite | [https://github.com/freecores/altor32/tree/master/rtl/cpu_lite](https://github.com/freecores/altor32/tree/master/rtl/cpu_lite) |
| avr_core | [https://github.com/freecores/avr_core](https://github.com/freecores/avr_core) |
| caes | [https://opencores.org/projects/sc2v](https://opencores.org/projects/sc2v) |
| cordic | [https://github.com/freecores/verilog_cordic_core](https://github.com/freecores/verilog_cordic_core) |
| des | [https://github.com/freecores/des](https://github.com/freecores/des) |
| dma_ahb32 | [https://github.com/freecores/dma_ahb](https://github.com/freecores/dma_ahb) |
| dma_ahb64 | [https://github.com/freecores/dma_ahb](https://github.com/freecores/dma_ahb) |
| dna_sequence_aligner | [https://github.com/freecores/seqalign](https://github.com/freecores/seqalign) |
| eth_mac | [https://github.com/freecores/ethmac](https://github.com/freecores/ethmac) |
| fht_2D | [https://github.com/freecores/two_dimensional_fast_hartley_transform](https://github.com/freecores/two_dimensional_fast_hartley_transform) |
| generic_fifo_dc | [https://github.com/freecores/generic_fifos#](https://github.com/freecores/generic_fifos#) |
| i2c | [https://github.com/freecores/i2c](https://github.com/freecores/i2c) |
| ima_adpcm_dec | [https://github.com/freecores/ima_adpcm_enc_dec#](https://github.com/freecores/ima_adpcm_enc_dec#) |
| ima_adpcm_enc | [https://github.com/freecores/ima_adpcm_enc_dec#](https://github.com/freecores/ima_adpcm_enc_dec#) |
| jpegencode | [https://github.com/freecores/jpegencode](https://github.com/freecores/jpegencode) |
| keccak | [https://github.com/freecores/sha3](https://github.com/freecores/sha3) |
| mcs4 | [https://github.com/freecores/mcs-4](https://github.com/freecores/mcs-4) |
| mesi_isc | [https://github.com/freecores/mesi_isc](https://github.com/freecores/mesi_isc) |
| mips32r1 | [https://github.com/freecores/mips32r1](https://github.com/freecores/mips32r1) |
| mips_16 | [https://github.com/freecores/mips_16](https://github.com/freecores/mips_16) |
| mips_core | [https://opencores.org/projects/mips789](https://opencores.org/projects/mips789) |
| mmuart | [https://github.com/freecores/mmuart/tree/master](https://github.com/freecores/mmuart/tree/master) |
| nextz80_cpu | [https://github.com/freecores/nextz80](https://github.com/freecores/nextz80) |
| oc8051 | [https://github.com/freecores/8051](https://github.com/freecores/8051) |
| openmsp430 | [https://github.com/freecores/openmsp430](https://github.com/freecores/openmsp430) |
| or1200_hp | [https://github.com/freecores/or1200_hp](https://github.com/freecores/or1200_hp) |
| othello | [https://github.com/freecores/othellogame](https://github.com/freecores/othellogame) |
| p16c5x | [https://github.com/freecores/p16c5x](https://github.com/freecores/p16c5x) |
| pid_controller | [https://github.com/freecores/pid_controller](https://github.com/freecores/pid_controller) |
| pit_top | [https://opencores.org/projects/pit](https://opencores.org/projects/pit) |
| present_encryptor_top | [https://github.com/freecores/present_encryptor](https://github.com/freecores/present_encryptor) |
| ps2_top | [https://github.com/freecores/ps2](https://github.com/freecores/ps2) |
| ptc | [https://github.com/freecores/ptc](https://github.com/freecores/ptc) |
| qrisc32 | [https://github.com/freecores/qrisc32](https://github.com/freecores/qrisc32) |
| rc4 | [https://github.com/freecores/rc4-prbs](https://github.com/freecores/rc4-prbs) |
| riscv_ss_32 | [https://github.com/risclite/SuperScalar-RISCV-CPU](https://github.com/risclite/SuperScalar-RISCV-CPU) |
| s1238 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s13207 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s1423 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s1488 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s15850 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s35932 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s382 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s38417 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s38584 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s420 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s5378 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s641 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s713 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| s9234 | [https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89](https://github.com/santoshsmalagi/Benchmarks/tree/main/ISCAS89) |
| sasc | [https://github.com/freecores/sasc](https://github.com/freecores/sasc) |
| sbd_sqrt_fp | [https://github.com/freecores/sbd_sqrt_fp](https://github.com/freecores/sbd_sqrt_fp) |
| sdram | [https://github.com/freecores/sdram](https://github.com/freecores/sdram) |
| sha1 | [https://github.com/freecores/sha_core/tree/master](https://github.com/freecores/sha_core/tree/master) |
| sha256 | [https://github.com/freecores/sha_core/tree/master](https://github.com/freecores/sha_core/tree/master) |
| sha3_fast | [https://github.com/freecores/sha3/tree/master](https://github.com/freecores/sha3/tree/master) |
| sha3_slow | [https://github.com/freecores/sha3/tree/master](https://github.com/freecores/sha3/tree/master) |
| sha512 | [https://github.com/freecores/sha_core/tree/master](https://github.com/freecores/sha_core/tree/master) |
| signed_integer_divider | [https://github.com/freecores/signed_integer_divider](https://github.com/freecores/signed_integer_divider) |
| simple_spi_top | [https://github.com/freecores/simple_spi](https://github.com/freecores/simple_spi) |
| spi_top | [https://github.com/freecores/spi](https://github.com/freecores/spi) |
| spigpio | [https://opencores.org/projects/spislave](https://opencores.org/projects/spislave) |
| ss_pcm | [https://github.com/freecores/ss_pcm/tree/master](https://github.com/freecores/ss_pcm/tree/master) |
| ssp_uart | [https://github.com/freecores/ssp_uart](https://github.com/freecores/ssp_uart) |
| statled | [https://github.com/freecores/statled](https://github.com/freecores/statled) |
| sub86 | [https://github.com/freecores/sub86](https://github.com/freecores/sub86) |
| sxp | [https://github.com/freecores/sxp](https://github.com/freecores/sxp) |
| t6507lp | [https://opencores.org/projects/t6507lp](https://opencores.org/projects/t6507lp) |
| tiny_spi | [https://github.com/freecores/tiny_spi](https://github.com/freecores/tiny_spi) |
| tv80 | [https://github.com/freecores/tv80](https://github.com/freecores/tv80) |
| uart2bus | [https://github.com/freecores/uart2bus](https://github.com/freecores/uart2bus) |
| uart2spi | [https://github.com/freecores/uart2spi/tree/master](https://github.com/freecores/uart2spi/tree/master) |
| usb2uart | [https://github.com/freecores/usb2uart](https://github.com/freecores/usb2uart) |
| usb_phy | [https://github.com/freecores/usb_phy](https://github.com/freecores/usb_phy) |
| warp | [https://github.com/freecores/warp](https://github.com/freecores/warp) |
| watchdog | [https://github.com/freecores/watchdog/tree/master](https://github.com/freecores/watchdog/tree/master) |
| wb_dma | [https://github.com/freecores/wb_dma/tree/master](https://github.com/freecores/wb_dma/tree/master) |
| wishbone_2_ahb | [https://github.com/freecores/wisbone_2_ahb](https://github.com/freecores/wisbone_2_ahb) |
| xgate | [https://github.com/freecores/xgate](https://github.com/freecores/xgate) |
| xge_mac | [https://github.com/freecores/xge_mac](https://github.com/freecores/xge_mac) |
| xtea | [https://github.com/freecores/xtea](https://github.com/freecores/xtea) |
| y80 | [https://github.com/freecores/y80e](https://github.com/freecores/y80e) |
| zipcpu | [https://github.com/ZipCPU/s6soc](https://github.com/ZipCPU/s6soc) |
