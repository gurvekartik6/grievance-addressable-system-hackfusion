import asyncio

from sqlalchemy import text

from backend.app.infrastructure.database.engine import engine


async def main():
    async with engine.connect() as connection:
        result = await connection.execute(
            text("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE'
            """)
        )

        table_count = result.scalar_one()

        print(f"Tables found in Neon: {table_count}")

        result = await connection.execute(
            text("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                ORDER BY tablename
            """)
        )

        for row in result:
            print(row.tablename)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())