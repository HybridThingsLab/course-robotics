import logging

from pythonosc import osc_bundle_builder, osc_message_builder
from pythonosc.udp_client import SimpleUDPClient


class OSCSender:
    """Sends the robot data as one OSC bundle: one message per value.
    Several values (e.g. actualQ): /ur5e/actualQ/0 ... /ur5e/actualQ/5
    One value (e.g. robotMode):    /ur5e/robotMode"""

    def __init__(self, host: str, port: int) -> None:
        self.oscclient = SimpleUDPClient(host, port)
        logging.info("Sending OSC to %s:%s", host, port)

    def sendData(self, data: dict) -> None:
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        for name, values in data.items():
            if isinstance(values, (list, tuple)):
                for i, value in enumerate(values):
                    bundle.add_content(self._message(f"/ur5e/{name}/{i}", value))
            else:
                bundle.add_content(self._message(f"/ur5e/{name}", values))
        self.oscclient.send(bundle.build())

    @staticmethod
    def _message(address, value):
        msg = osc_message_builder.OscMessageBuilder(address=address)
        msg.add_arg(value)
        return msg.build()
