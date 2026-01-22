# Switch with VLAN and Spanning Tree Protocol

    This python file simulates a basic switch with support for VLANs and implements Spanning Tree Protocol to
prevent network loops. The code handles Ethernet frames, VLAN tagging, MAC address learning, and STP. By following STP
principles, it ensures a loop-free network topology by designating a root switch and blocking redundant paths. VLAN
functionality includes adding and removing VLAN headers on trunk ports and forwarding frames according to VLAN configurations.


### FEATURES:

    • Port States: Ports can be in NOSTATE(only until they are updated from the stp_init()), LISTENING, BLOCKING, or DESIGNATED
      states based on STP logic.
    • MAC Address Table: Stores MAC address and corresponding port mappings for efficient frame forwarding. The MAC Address 
      Table is stored as a map, that uses as the key the MAC Address and as the value the interface.
    • VLAN Support: Manages VLAN tagging and untagging for trunk ports.
    • Spanning Tree Protocol (STP): 
        • Root Bridge Election:
            • At initialization, each switch considers itself the root bridge.
            • When a switch receives a BPDU from another switch, it compares its ID with the bridge ID in the BPDU.
            • The switch with the lowest bridge ID in the network is elected as the root bridge. All other switches
              then calculate the shortest path to this root.
        • Path Cost Calculation:
            • Each port is assigned a path cost, representing the cost of reaching the root bridge through that port.
            • Initially, each switch sets its path cost to zero, assuming itself to be the root.
            • If a switch receives a BPDU indicating a lower-cost path to the root, it updates its path cost accordingly and designates
              that port as its Root Port. In this implementation it is set that each trunk connection has the cost of 10. (all links have 100Mbps)
        • Port Roles and States:
            • Each port on a switch is assigned a role based on its position in the STP topology:
                • Root Port: The port with the lowest path cost to reach the root bridge. Each switch (except the root) has one Root Port,
                which is used to forward frames towards the root bridge.
                • Designated Port: The port on each switch with the lowest path cost to reach a particular segment of the network. Designated
                ports forward frames to and from their segments.
                • Blocked Port: Ports that do not forward frames to prevent loops. Blocked ports remain in a Blocking state unless a topology
                change occurs. Only trunk ports can be in this state.
            • In this implementation, trunk ports default to a BLOCKING state initially, while access ports are set to DESIGNATED. This
              helps ensure that no loops are created across trunk links when the network first initializes.
        • BPDU Exchange:
            • BPDU frames are periodically sent by each switch to advertise their root bridge ID, path cost, and bridge ID.
            • When a switch receives a BPDU, it parses it to extract the root bridge ID, root path cost, and sender’s bridge ID.
            • If the received BPDU contains a better (lower-cost) path to the root, the switch updates its own root bridge information
              and adjusts its port states.
            • If the switch is the root bridge, it periodically sends BPDUs out on all trunk ports to announce itself as the root.
        • Periodic BPDU Broadcast:
            • A separate process continuously sends BPDU frames from the root bridge to maintain the STP topology.
            • Other switches receive these BPDUs and adjust their port states as necessary. If a topology change is detected (a
              better path to the root), the states of the ports are recalculated to ensure network stability.

### FUNCTION DESCRIPTIONS:

 1. parse_ethernet_header(data)
    • Arguments:
        • data: A raw Ethernet frame (byte array).
    • Purpose: Parses an Ethernet frame to extract the destination MAC, source MAC, EtherType, and VLAN ID (if present).
      It checks for a VLAN tag and, if found, extracts the VLAN ID.
    • Returns: A tuple containing dest_mac, src_mac, ether_type, and vlan_id.


 2. create_vlan_tag(vlan_id)
    • Arguments:
        • vlan_id: An integer representing the VLAN ID.
    • Purpose: Constructs a VLAN tag for an Ethernet frame, using the 802.1Q standard with a specified VLAN ID.
    • Returns: A byte array representing the VLAN tag.


 3. create_BPDU_frame(port_id)
    • Arguments:
        • port_id: An integer representing the ID of the port sending the BPDU.
    • Purpose: Creates a BPDU (Bridge Protocol Data Unit) frame that includes STP control information, such as bridge IDs 
      and path cost, which is essential for determining the root bridge and path selection in STP.
    • Returns: A tuple containing the BPDU frame (byte array) and the length of the frame.


 4. parse_BPDU_frame(data)
    • Arguments:
        • data: A raw BPDU frame (byte array).
    • Purpose: Extracts key STP information from a received BPDU frame, including the root bridge ID, path cost, and 
      sender's bridge ID.
    • Returns: A tuple containing received_root_bridge_id, received_root_path_cost, received_bridge_id, and received_port_id.


 5. init_stp()
    • Arguments: None.
    • Purpose: Initializes STP by setting up the bridge ID, root bridge ID, and path cost. It configures trunk ports as 
      BLOCKING and access ports as DESIGNATED initially, ensuring proper STP states based on VLAN configurations.
    • Returns: None.


 6. send_bdpu_every_sec()
    • Arguments: None.
    • Purpose: Runs in a separate thread and periodically sends BPDU frames on all trunk ports if the switch is the root
      bridge. This is part of maintaining STP by advertising the switch's bridge information.
    • Returns: None.

 7. update_mac_table(interface, src_mac)
    • Arguments:
        • interface: The Port object representing the incoming interface.
        • src_mac: The source MAC address of the incoming frame.
    • Purpose: Updates the switch’s MAC table with the source MAC address and the interface on which the frame was received,
      allowing the switch to learn which port to forward future frames for that MAC address.
    • Returns: None.


 8. send_to_interfaces(interfaces, data, length, vlan_id)
    • Arguments:
        • interfaces: A list of Port objects representing the target interfaces.
        • data: The Ethernet frame (byte array) to be sent.
        • length: The length of the frame in bytes.
        • vlan_id: The VLAN ID of the frame.
    • Purpose: Sends the frame to each specified interface. If an interface is a trunk, the VLAN ID is added as a tag to the frame.
    • Returns: None.



 9. add_vlan_header(data, length, vlan_id)
    • Arguments:
        • data: The Ethernet frame (byte array).
        • length: The length of the frame in bytes.
        • vlan_id: The VLAN ID to be added.
    • Purpose: Adds a VLAN tag to the frame data when it is forwarded through a trunk port.
    • Returns: The modified data with VLAN tag and the new length.


 10. remove_vlan_header(data, length)
    • Arguments:
        • data: The Ethernet frame (byte array).
        • length: The length of the frame in bytes.
    • Purpose: Removes the VLAN header from a frame, typically before forwarding it to a non-trunk port.
    • Returns: The modified data without VLAN tag and the new length.


 11. compute_exit_interfaces(dest_mac, all_interfaces)
    • Arguments:
        • dest_mac: The destination MAC address for the frame.
        • all_interfaces: Dictionary of all Port objects on the switch.
    • Purpose: Determines the appropriate interfaces to forward the frame based on the destination MAC address. If the MAC address is
      known, it forwards to the specific port; otherwise, it floods all ports.
    • Returns: A list of Port objects to which the frame should be sent.


 12. compute_exit_interfaces_VLAN(interfaces, vlan_id, source_interface)
    • Arguments:
        • interfaces: A list of Port objects representing possible target interfaces.
        • vlan_id: The VLAN ID associated with the frame.
        • source_interface: The Port object where the frame arrived.
    • Purpose: Filters the exit interfaces to include only those with the same VLAN ID, supporting VLAN-aware forwarding. It adjusts
      VLAN tagging as needed based on the interface type.
    • Returns: A tuple with the filtered interfaces, updated VLAN ID, and a flag indicating whether to remove the VLAN header.


 13. remove_initial_interface(interfaces, initial_interface)
    • Arguments:
        • interfaces: A list of Port objects.
        • initial_interface: The Port object where the frame was received.
    • Purpose: Removes the source interface from the list of exit interfaces to avoid looping the frame back to its origin.
    • Returns: The filtered list of Port objects.


 14. read_VLAN_config(switch_id, num_interfaces)
    • Arguments:
        • switch_id: The identifier for this switch, used to locate its configuration file.
        • num_interfaces: The number of interfaces on the switch.
    • Purpose: Reads the VLAN configuration file for the switch, setting up each interface with its VLAN ID and initial state.
    • Returns: None.


 15. stp_logic(data, interface)
    • Arguments:
        • data: A BPDU frame received (byte array).
        • interface: The Port object representing the interface on which the frame was received.
    • Purpose: Executes the STP logic to manage root bridge selection and path cost. Based on the received BPDU information, it
      updates the root bridge ID, root path cost, and port states to ensure a loop-free topology.
    • Returns: None.


 16. is_bpdu_data(data)
    • Arguments:
        • data: An Ethernet frame (byte array).
    • Purpose: Checks if the frame is a BPDU based on specific byte values in the data.
    • Returns: True if the frame is a BPDU, otherwise False.


 17. main()
    • Arguments: None.
    • Purpose: The main loop initializes STP and configures VLANs. It listens for incoming frames, handles STP processing for
      BPDUs, and forwards frames to the appropriate ports based on MAC and VLAN logic.
    • Returns: None.
