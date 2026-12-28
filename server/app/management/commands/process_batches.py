from django.core.management.base import BaseCommand

from app import services


class Command(BaseCommand):
    help = "Process pending batches"

    def handle(self, *args, **options):
        files = []
        for language, folders in services.list_book_batch_upload_files().items():
            for upload_id, filenames in folders.items():
                for filename in filenames:
                    flag = services.book_to_upload(language, upload_id, filename)

                    if flag is None:
                        services.mark_book_to_upload(language, upload_id, filename, False)
                        flag = False

                    files.append({
                        "file_name": filename,
                        "flag": services.book_process_key(language, upload_id, filename),
                        "status": flag,
                    })

        self.stdout.write(str(files))
