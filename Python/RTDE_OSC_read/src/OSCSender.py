import logging

from pythonosc import osc_bundle_builder, osc_message_builder
from pythonosc.udp_client import SimpleUDPClient


class OSCSender:
    """Sends the robot data as one OSC bundle with one message per value:
    /ur5e/actualQ/0 ... /ur5e/actualQ/5 and /ur5e/actualTCPPose/0 ... /ur5e/actualTCPPose/5"""

    def __init__(self, host: str, port: int) -> None:
        self.oscclient = SimpleUDPClient(host, port)
        logging.info("Sending OSC to %s:%s", host, port)

    def sendData(self, data: dict) -> None:
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        for name in ("actualQ", "actualTCPPose"):
            for i, value in enumerate(data[name]):
                msg = osc_message_builder.OscMessageBuilder(address=f"/ur5e/{name}/{i}")
                msg.add_arg(value)
                bundle.add_content(msg.build())
        self.oscclient.send(bundle.build())
