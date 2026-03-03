# Switch Implementation - Data Link Layer Simulation

## Project Overview
This project implements the functional logic of a network switch, operating at the Data Link Layer. 
The implementation covers three major networking pillars: MAC address learning and forwarding, VLAN
support via 802.1Q tagging, and loop prevention using a simplified Spanning Tree Protocol.

The simulation environment is built on **Mininet**, which allows for testing against real kernel
network stacks and application code in a virtualized Linux environment.



## Core Features

### 1. MAC Table and Forwarding Logic
* **Dynamic Learning**: For every received Ethernet frame, the switch maps the source MAC address
to the ingress port in a local `MAC_Table`.
* **Forwarding Decisions**: If the destination MAC is known, the frame is sent to the mapped port.
* **Flooding**: If the destination is unknown (unicast) or a broadcast address, the switch floods
the frame to all other eligible ports.


### 2. Virtual LAN (VLAN) Support
* **Port Types**: Supports **Access** ports for host connections and **Trunk** ports for switch-to-switch interconnects.
* **802.1Q Tagging**: 
    * Adds a 4-byte VLAN tag (TPID `0x8200`) when a frame enters an Access port and exits a Trunk port.
    * Removes the tag when a frame exits an Access port belonging to the relevant VLAN.
* **Isolation**: Traffic is strictly filtered to ensure hosts in different VLANs cannot communicate directly at Layer 2.


### 3. Spanning Tree Protocol (STP)
* **Loop Prevention**: Implements the 802.1d standard to reduce the network topology to a loop-free tree.
* **BPDU Processing**: Switches exchange Bridge Protocol Data Units to elect a Root Bridge (based on the lowest priority value).
* **Port States**: Trunk ports transition between **Blocking** (discarding frames) and **Listening** (forwarding frames)
based on their path cost to the Root Bridge.



## Technical Specifications
* **Language**: Python 3.8+ (or C/C++ via the provided library).
* **API**: Interacts with the data link layer using `recv_from_any_link()`, `send_to_link()`, and `get_switch_mac()`.
* **Configuration**: Switch priorities and VLAN port assignments are loaded from `.cfg` files.

## Infrastructure Setup
### Prerequisites
The simulation requires a Linux environment with the following dependencies:
```
sudo apt update
sudo apt install mininet openvswitch-testcontroller tshark python3-click python3-scapy xterm python3-pip
sudo pip3 install mininet
```


## Running the Project

 1. **Initialize the Topology**:
  ```
  sudo python3 checker/topo.py
  ```
  This command sets up the virtual hosts and switches and opens terminal windows for each.


 2. **Start the Switch Logic**:
 In the terminal of a specific switch:
 ```
 make run_switch SWITCH_ID=0
 ```

## Testing
 - **Manual Testing:** Use ping hostX from host terminals to verify connectivity.
 - **Traffic Analysis:** Use wireshark on switch interfaces to inspect 802.1Q tags and BPDU packets.
 - **Automated Checker:**
  ```
  ./checker/checker.sh
  ```

  The checker validates the implementation against specific test cases for switching, VLAN, and STP.


## Project Structure
 - **switch.py:** Main implementation file containing the switch logic
 - **wrappers.py:** Python wrappers for the C-based data link library
 - **configs/:** Directory containing switch configuration files (switchX.cfg)
 - **checker/:** Automated testing and topology scripts

