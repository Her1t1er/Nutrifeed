"""Register, evaluate and deploy a model directory in MODEL_DIR in one go (the same steps as the admin API).

    python -m scripts.deploy_model mobilenetv2-web-2026.12.17 --top1 0.508 --admin-email admin@example.org

The model must meet the deployment criteria (MODEL_DEPLOY_MIN_TOP1_ACCURACY, ...). If the version is already
registered, it is evaluated and deployed again rather than registered twice. Every step is audit-logged under
the given administrator.
"""

import argparse
import sys

from sqlalchemy import select

from app.ai.model_config import ModelConfigError, load_model_config
from app.core.errors import AppError
from app.database.session import session_scope
from app.models.ai_model import ModelVersion
from app.models.enums import UserRole
from app.models.user import User
from app.services import model_service


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("artifact_path", help="Model directory, relative to MODEL_DIR")
    parser.add_argument("--top1", type=float, required=True, help="Top-1 accuracy on held-out data")
    parser.add_argument("--top3", type=float, default=None, help="Top-3 accuracy, if measured")
    parser.add_argument("--admin-email", default=None, help="Administrator to record as actor (default: first admin)")
    parser.add_argument("--notes", default=None)
    args = parser.parse_args()

    try:
        with session_scope() as db:
            q = select(User).where(User.role == UserRole.ADMIN)
            if args.admin_email:
                q = q.where(User.email == args.admin_email.strip().lower())
            admin = db.scalars(q.order_by(User.created_at)).first()
            if admin is None:
                print("No administrator found (create one with python -m scripts.create_admin).", file=sys.stderr)
                return 1

            config_version = load_model_config(model_service._resolve_model_dir(args.artifact_path)).version
            m = db.scalar(select(ModelVersion).where(ModelVersion.version == config_version))
            if m is None:
                m = model_service.register(db, admin, artifact_path=args.artifact_path, notes=args.notes,
                                           dataset_version_id=None, training_job_id=None)
                print(f"Registered {m.version} ({m.runtime} runtime, {len(m.class_labels)} labels)")
            if m.is_active:
                print(f"{m.version} is already the active model.")
                return 0
            metrics = {"top1_accuracy": args.top1}
            if args.top3 is not None:
                metrics["top3_accuracy"] = args.top3
            ev = model_service.record_evaluation(db, admin, m.id, metrics=metrics, dataset_version_id=None,
                                                 notes=args.notes)
            if not ev.passed:
                print("Evaluation did not meet the deployment criteria: " + "; ".join(ev.failure_reasons),
                      file=sys.stderr)
                return 1
            model_service.deploy(db, admin, m.id)
            print(f"Deployed {m.version}: it is now the active food recognition model.")
    except AppError as exc:
        print(f"{exc.__class__.__name__}: {exc.message}" + (f" {exc.details}" if exc.details else ""), file=sys.stderr)
        return 1
    except ModelConfigError as exc:
        print(f"Invalid model_config.json: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
