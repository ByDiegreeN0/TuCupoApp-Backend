from apps.faq.models import FaqItem


def test_lists_in_the_order_set_by_the_business(client_api, business):
    last = FaqItem.objects.create(
        business=business, position=2, question="¿Cómo pago?", answer="En el local."
    )
    first = FaqItem.objects.create(
        business=business,
        position=1,
        question="¿Puedo cancelar mi cita?",
        answer="Sí, desde el detalle.",
    )
    response = client_api.get("/v1/faq")
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(first.id),
            "question": "¿Puedo cancelar mi cita?",
            "answer": "Sí, desde el detalle.",
        },
        {"id": str(last.id), "question": "¿Cómo pago?", "answer": "En el local."},
    ]


def test_without_questions_answers_an_empty_list(client_api):
    assert client_api.get("/v1/faq").json() == []
