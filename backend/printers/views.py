import logging
import socket

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from .models import Printer
from .serializers import PrinterSerializer, TestLabelSerializer
from .services import print_test_label as send_test_label
from .services import read_tape_status

logger = logging.getLogger(__name__)


class PrinterViewSet(viewsets.ModelViewSet):
    queryset = Printer.objects.all()
    serializer_class = PrinterSerializer
    permission_classes = [IsAdminUser]

    @action(detail=True, methods=["post"], url_path="check-connection")
    def check_connection(self, request, pk=None):
        printer = self.get_object()
        try:
            connection = socket.create_connection(
                (printer.ip_address, printer.port), timeout=2
            )
            connection.close()
        except TimeoutError:
            return Response(
                {"status": "timeout", "detail": "Geen antwoord binnen 2 seconden."}
            )
        except OSError:
            return Response(
                {"status": "unreachable", "detail": "Verbinding mislukt."}
            )
        return Response(
            {"status": "reachable", "detail": "TCP-poort bereikbaar."}
        )

    @action(detail=True, methods=["post"], url_path="detect-tape")
    def detect_tape(self, request, pk=None):
        printer = self.get_object()
        try:
            return Response(read_tape_status(printer))
        except (OSError, ValueError):
            return Response(
                {"detail": "Tape niet automatisch gedetecteerd. Kies de breedte handmatig."},
                status=502,
            )

    @action(detail=True, methods=["post"], url_path="print-test-label")
    def print_test_label(self, request, pk=None):
        printer = self.get_object()
        values = TestLabelSerializer(data=request.data)
        values.is_valid(raise_exception=True)
        try:
            send_test_label(printer, values.validated_data['tape_width_mm'])
        except Exception:
            logger.exception(
                "Printer test label failed",
                extra={"printer_id": printer.pk, "printer_model": printer.model},
            )
            return Response(
                {"status": "failed", "detail": "Afdrukken mislukt."}, status=502
            )
        return Response(
            {
                "status": "sent",
                "detail": "Testlabel verzonden; fysieke afdruk niet bevestigd.",
            }
        )
