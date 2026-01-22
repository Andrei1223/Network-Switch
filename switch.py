#!/usr/bin/python3
import sys
import struct
import wrapper
import threading
import time
from wrapper import recv_from_any_link, send_to_link, get_switch_mac, get_interface_name

# initial state for the ports until the stp_init function si called, all ports are in this state
NOSTATE = 100
# state in which the ports dont forward any data, they listen only for BPDU packets
LISTENING = 101
BLOCKING = 102
# state in which the ports forward data as usual
DESIGNATED = 103

class Port:
    def __init__(self, id, state, vlan_id):
        self.id = id
        self.state = state
        self.vlan_id = vlan_id

REMOVE_HEADER = 0x99ff4

BPDU_DEST = b'\x01\x80\xC2\x00\x00\x00'

VLAN_TRUNK = -100

# map that stores all the interfaces
switch_interfaces = {}

# map that stores the mac table for the switch
mac_table = {}

num_interfaces = 0

# for STP
switch_priority = -1

own_bridge_id = -1
root_bridge_id = -1
root_path_cost = 0
root_port = None

def parse_ethernet_header(data):
    # Unpack the header fields from the byte array
    # dest_mac, src_mac, ethertype = struct.unpack('!6s6sH', data[:14])
    dest_mac = data[0:6]
    src_mac = data[6:12]
    
    # Extract ethertype. Under 802.1Q, this may be the bytes from the VLAN TAG
    ether_type = (data[12] << 8) + data[13]

    vlan_id = -1
    # Check for VLAN tag (0x8100 in network byte order is b'\x81\x00')
    if ether_type == 0x8200:
        vlan_tci = int.from_bytes(data[14:16], byteorder='big')
        vlan_id = vlan_tci & 0x0FFF  # extract the 12-bit VLAN ID
        ether_type = (data[16] << 8) + data[17]

    return dest_mac, src_mac, ether_type, vlan_id

def create_vlan_tag(vlan_id):
    # 0x8100 for the Ethertype for 802.1Q
    # vlan_id & 0x0FFF ensures that only the last 12 bits are used
    return struct.pack('!H', 0x8200) + struct.pack('!H', vlan_id & 0x0FFF)

"""
    BDPU control custom structure :

    uint8_t  flags;
    uint8_t  root_bridge_id[8];
    uint32_t root_path_cost;
    uint8_t  bridge_id[8];
    uint16_t port_id;
    uint16_t message_age;
    uint16_t max_age;
    uint16_t hello_time;
    uint16_t forward_delay;

"""     

# function that create a BPDU frame and returns an array of bytes
def create_BPDU_frame(port_id):
    # initialize the empty array
    
    # 6s = 6 byte string
    # H = unsigned short
    # B = byte
    # I = unsigned int
    format_bpdu = '>6s6sH'
    llc_and_bpdu_header_format = 'BBBHBB'
    bpdu_control_format = 'B8sI8sHHHHH'
    
    # add the llc and the bpdu headers format
    format_bpdu += llc_and_bpdu_header_format

    # add the bpdu control frame format
    format_bpdu += bpdu_control_format    

    frame = struct.pack(
        format_bpdu,
        BPDU_DEST, # destination MAC address
        get_switch_mac(), # source MAC address
        38, # length
        
        # LLC header:
        
        0x42, # DSAP
        0x42, # SSAP
        0x03, # control
        
        # BPDU header:
        
        0x0000, # protocol ID
        0x00, # protocol version identifier
        0x00, # BPDU type
        
        # BPDU control:
        
        0x00, # uint8_t  flags
        root_bridge_id, # uint8_t  root_bridge_id[8]
        root_path_cost, # uint32_t root_path_cost
        own_bridge_id, # uint8_t  bridge_id[8]
        port_id, # uint16_t  port_id
        0x0000, # uint16_t message_age;
        0x0000, # uint16_t max_age;
        0x0000, # uint16_t hello_time;
        0x0000 # uint16_t forward_delay;
    )

    return frame, 52 # return the data and the length

# function that parses a BPDU frame and extracts the own_bridge_id and the root_bridge_id
def parse_BPDU_frame(data):

    received_root_bridge_id = data[22:30]
    
    # convert from bytes to int
    received_root_path_cost = int.from_bytes(data[30:34], byteorder='big')
    
    received_bridge_id = data[34:42]
    
    # convert from bytes to short
    received_port_id = struct.unpack('>H', data[42:44])[0]
    
    return received_root_bridge_id,\
            received_root_path_cost,\
                received_bridge_id,\
                    received_port_id

def init_stp():
    # declare the variables as global to modify the value
    global own_bridge_id
    global root_bridge_id
    global root_path_cost
    global switch_interfaces
    
    #print(switch_interfaces)
    
    # set trunk ports to BLOCKING and the other ports to DESIGNATED
    for port in switch_interfaces.values():
        if port.vlan_id == VLAN_TRUNK:
            port.state = BLOCKING
        else:
            port.state = DESIGNATED
    
            
    # initialize bridge id
    # convert from interger to 8 bytes array storing the integer
    own_bridge_id = switch_priority.to_bytes(8, byteorder='big')
    root_bridge_id = own_bridge_id
    root_path_cost = 0
    
    # if the switch is the root make all trunk ports to designated
    if own_bridge_id == root_bridge_id:
        for port in switch_interfaces.values():
            port.state = DESIGNATED

def send_bdpu_every_sec():
    while True:
        # send BPDU only if the switch is root
        if own_bridge_id == root_bridge_id:

            # send on all trunk ports
            for port in switch_interfaces.values():
                if port.vlan_id == VLAN_TRUNK:
                    data, len = create_BPDU_frame(port.id)
                    send_to_link(port.id, len, data)
        
        time.sleep(1)
    
# function that changes the entries in the MAC table based on the received data
def update_mac_table(interface, src_mac):
    mac_table[src_mac] = interface.id

# function that sends the data to all the ports that remain after the criteria 
def send_to_interfaces(interfaces, data, length, vlan_id):
    for port in interfaces:
        #print(f"send data on {port.id}")
        # check the vlan id of the interface(assume all packets have no vlan id header)
        if port.vlan_id == VLAN_TRUNK:
            # add the vlan id header
            data, length = add_vlan_header(data, length, vlan_id)
        
        send_to_link(port.id, length, data)

# function that adds the vlan header only then the raw data is sent on a trunk interface
def add_vlan_header(data, length, vlan_id):
    data = data[0:12] + create_vlan_tag(vlan_id) + data[12:]
    length += 4
    
    return data, length

# function used to remove the vlan header in order to have the same data
def remove_vlan_header(data, length):
    
    data = data[0:12] + data[16:]

    length -= 4
    
    return data, length

# function that decides on which routes the data is leaving
def compute_exit_interfaces(dest_mac, all_interfaces):
    # if there is an entry in the MAC table send the data on that interface
    if dest_mac in mac_table:
        return [switch_interfaces[mac_table[dest_mac]]]
    # if there is no entry send on all the interfaces
    else:
        # convert from dictionary to array
        return list(all_interfaces.values())

# function that decides on which routes the data is leaving keeping track of the VLAN id
def compute_exit_interfaces_VLAN(interfaces, vlan_id, source_interface):
    
    # check if the data has no vlan(it came from a host)
    if vlan_id == -1:
        # assign a vlan id based on the interface the data arrived
        vlan_id = source_interface.vlan_id
        
        if vlan_id == VLAN_TRUNK:
            print("ERROR: data came from trunk and has no vlan_id!")
        
        # delete the interfaces that don't have the same VLAN
        interfaces = [port for port in interfaces if port.vlan_id == vlan_id or port.vlan_id == VLAN_TRUNK]

        # the data has no header
        return interfaces, vlan_id, None
    else:
        # data came from another switch

        # delete the interfaces that don't have the same VLAN
        interfaces = [port for port in interfaces if port.vlan_id == vlan_id or port.vlan_id == VLAN_TRUNK]
        
        # remove the header and add it later based on the interface the data is sent
        return interfaces, vlan_id, REMOVE_HEADER
    
# function that removes the initial interface on which the data enterd the switch
def remove_initial_interface(interfaces, inital_interface):
    return [i for i in interfaces if i != inital_interface]

# function that opens the config file and reads the vlan configuration for each interface
def read_VLAN_config(switch_id, num_interfaces):
    # create the file path with the custom switch id
    file_path = f"configs/switch{switch_id}.cfg"
    
    global switch_priority

    with open(file_path, "rt") as file:
        switch_priority = int(file.readline().strip())
        
        # read the VLAN id
        for i in range(0, num_interfaces):
            value = file.readline().strip()
            
            # get the value after the first white space
            value = value.split(" ", 1)
            
            if len(value) > 1:
                if value[1] == 'T':
                    value = VLAN_TRUNK
                else:
                    value = int(value[1])
            
            switch_interfaces[i] = Port(i, state=NOSTATE, vlan_id=value)

# function that implements the main STP algorithm
def stp_logic(data, interface):
    global root_path_cost
    global root_bridge_id
    global root_port
    global switch_interfaces

    # get the root bridge id, cost, briged id and port
    recv_root_id, recv_root_cost, recv_bridge_id, _ = parse_BPDU_frame(data)
    
    saved_root_id = root_bridge_id
    
    # the root if of the switch is wrong
    if recv_root_id < root_bridge_id:
        # update the root
        root_bridge_id = recv_root_id
        
        root_path_cost = recv_root_cost + 10
        
        # set the root port to the interface on which the data arrived
        root_port = interface
        
        # if the switch was the root, set all trunk ports to BLOCKING except the root port
        if saved_root_id == own_bridge_id:
            for p in switch_interfaces.values():
                if p.vlan_id == VLAN_TRUNK and p.id != root_port:
                    p.state = BLOCKING
        
        # make the root port to listen if it was blocking
        if switch_interfaces[root_port.id].state == BLOCKING:
            switch_interfaces[root_port.id].state = LISTENING
        
        # send the new BPDU frame to all the other trunk ports
        for p in switch_interfaces.values():
            if p.state == VLAN_TRUNK and p.id != root_port:
                data, len = create_BPDU_frame(p.id)
                send_to_link(p.id, len, data)
    
    # the root id of the switch is the same
    elif recv_root_id == root_bridge_id:
        
        # check if the root_port is the same as the port on which the packet arrived
        if interface == root_port and recv_root_cost + 10 < root_path_cost:
            root_path_cost = recv_root_cost + 10

        # if the port is not the root port
        elif interface != root_port:
            if recv_root_cost > root_path_cost:
                # check if the port is blocked
                if switch_interfaces[interface.id].state != DESIGNATED:
                    # make the port unblocked
                    switch_interfaces[interface.id].state = DESIGNATED

    elif recv_bridge_id == own_bridge_id:
        # block the port
        switch_interfaces[interface.id].state = BLOCKING
    else:
        # ignore BPDU
        pass
    
    # if the switch is root set all the trunk ports to listen
    if own_bridge_id == root_bridge_id:
        # set all trunk ports to be designated
        for p in switch_interfaces.values():
            if p.vlan_id == VLAN_TRUNK:
                p.state = DESIGNATED

# function that checks if a packet is a BPDU frame
def is_bpdu_data(data):
    # check if the 14th byte and 15th byte are 0x42
    return data[14] == 0x42 and data[15] == 0x42 and data[16] == 0x03

def main():
    # init returns the max interface number. Our interfaces
    # are 0, 1, 2, ..., init_ret value + 1
    switch_id = sys.argv[1]
    
    global num_interfaces

    num_interfaces = wrapper.init(sys.argv[2:])

    # read the switch config file
    read_VLAN_config(switch_id, num_interfaces)

    # initialize stp
    init_stp()

    # Create and start a new thread that deals with sending BDPU
    t = threading.Thread(target=send_bdpu_every_sec)
    t.start()

    while True:
        interface, data, length = recv_from_any_link()
        
        # change from index to actual object
        interface = switch_interfaces[interface]
        
        # parse the received BPDU frame
        if is_bpdu_data(data) == True:
            stp_logic(data, interface)
            continue

        # ignore the normal data that is recevied on BLOCKING trunk ports
        if interface.state == BLOCKING:
            continue
        
        # it arrives here only if a non BPDU packet is recevied on a DESIGNATED port
        
        dest_mac, src_mac, _, vlan_id = parse_ethernet_header(data)

        # Print the MAC src and MAC dst in human readable format
        dest_mac = ':'.join(f'{b:02x}' for b in dest_mac)
        src_mac = ':'.join(f'{b:02x}' for b in src_mac)

        update_mac_table(interface, src_mac)
        exit_interfaces = compute_exit_interfaces(dest_mac, switch_interfaces)

        # remove the interface on which the data arrived
        exit_interfaces = remove_initial_interface(exit_interfaces, interface)
        
        # update the exit interfaces array and the vlan id
        exit_interfaces, vlan_id, flag = compute_exit_interfaces_VLAN(exit_interfaces, vlan_id, source_interface=interface)
        
        if flag is not None:
            if flag == REMOVE_HEADER:
                # remove vlan tag
                data, length = remove_vlan_header(data, length)
        
        # remove the ports that are blocked
        exit_interfaces = [p for p in exit_interfaces if p.state != BLOCKING]

        send_to_interfaces(exit_interfaces, data, length, vlan_id)

if __name__ == "__main__":
    main()
