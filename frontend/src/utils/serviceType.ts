// Comment le backend remet ses tâches à un service : par Celery, ou par un message sur une queue
// d'un broker (« simple », RabbitMQ pour l'instant). Fixé par le premier worker qui s'enregistre.
export type ServiceType = "celery" | "simple";

export const SERVICE_TYPE_LABELS: Record<ServiceType, string> = {
  celery: "Celery",
  simple: "Simple (broker)",
};
