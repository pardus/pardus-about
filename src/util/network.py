import ipaddress
import os
import fcntl
import struct
import socket

import requests


# https://stackoverflow.com/questions/24196932/how-can-i-get-the-ip-address-from-a-nic-network-interface-controller-in-python
def get_local_ip():
    ret = []
    for ifname in os.listdir("/sys/class/net"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            ip = socket.inet_ntoa(
                fcntl.ioctl(
                    s.fileno(),
                    0x8915,  # SIOCGIFADDR
                    struct.pack("256s", ifname[:15].encode("utf-8")),
                )[20:24]
            )
            ret.append((ip, ifname))
        except Exception as e:
            print("{}: {}".format(ifname, e))
    return ret


def get_wan_ip():
    """Get WAN Ip adrerr. Uses http request."""
    with open(
        os.path.dirname(os.path.abspath(__file__)) + "/../../data/servers.txt", "r"
    ) as f:
        for server in f.read().strip().split("\n"):
            try:
                res = requests.get(server, timeout=3)
                if res.status_code == 200:
                    return str(ipaddress.ip_address(res.text.strip()))
            except (requests.exceptions.RequestException, ValueError):
                # Ignore server if an exception occurs or the response is not an IP
                continue

    return "0.0.0.0"


if __name__ == "__main__":
    print(get_local_ip(), get_wan_ip())
