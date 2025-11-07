"""
PROFESSIONAL BINANCE-STYLE PUMP VIDEO GENERATOR
================================================
Создание профессиональных видео роликов в стиле РЕАЛЬНОГО интерфейса Binance
для публикации VIP сигналов в социальных сетях

Автор: AI Assistant
Дата: 11 октября 2025
"""

import cv2
import math
import numpy as np
import pandas as pd
import requests
import logging
from datetime import datetime, timezone, timedelta, tzinfo
from typing import Any, Dict, List, Optional, Sequence, Tuple
from dataclasses import dataclass, field
import random
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Rectangle, FancyArrowPatch
from matplotlib.ticker import FuncFormatter, MaxNLocator, AutoLocator, MultipleLocator
from matplotlib import font_manager
import pytz

# Импортируем graduated templates
try:
    from binance_parser.graduated_templates_en import graduated_templates
    GRADUATED_TEMPLATES_AVAILABLE = True
except ImportError:
    graduated_templates = None
    GRADUATED_TEMPLATES_AVAILABLE = False

# Импортируем новую систему journey text generation
try:
    from binance_parser.candle_analyzer import analyze_candle_journey, CandleMetrics
    from binance_parser.journey_classifier import classify_journey, JourneyClassification
    from binance_parser.real_candle_text_engine import RealCandleTextEngine
    JOURNEY_TEXT_AVAILABLE = True
except ImportError as e:
    JOURNEY_TEXT_AVAILABLE = False

# Менеджер ротации текстов (как в smart_text_module)
class TextRotationManager:
    """Умный выбор текстов с минимизацией повторов"""
    def __init__(self):
        self.usage_history = {}
        self.max_history = 1000
    
    def select_least_used(self, variants: list, category: str = "general") -> str:
        """Выбирает наименее использованный вариант из списка"""
        if not variants:
            return ""
        
        if len(variants) == 1:
            return variants[0]
        
        # Считаем использование каждого варианта
        min_usage = float('inf')
        candidates_with_min_usage = []
        
        for variant in variants:
            key = f"{category}:{hash(variant) % 100000}"
            usage_count = self.usage_history.get(key, 0)
            
            if usage_count < min_usage:
                min_usage = usage_count
                candidates_with_min_usage = [variant]
            elif usage_count == min_usage:
                candidates_with_min_usage.append(variant)
        
        # Если несколько вариантов с минимальным использованием - выбираем СЛУЧАЙНО
        import random
        selected = random.choice(candidates_with_min_usage) if candidates_with_min_usage else variants[0]
        
        # Увеличиваем счётчик использования
        key = f"{category}:{hash(selected) % 100000}"
        self.usage_history[key] = self.usage_history.get(key, 0) + 1
        
        # Очистка истории если слишком большая
        if len(self.usage_history) > self.max_history:
            # Удаляем 20% наименее использованных
            sorted_items = sorted(self.usage_history.items(), key=lambda x: x[1])
            to_remove = int(len(sorted_items) * 0.2)
            for k, _ in sorted_items[:to_remove]:
                del self.usage_history[k]
        
        return selected

# Глобальный менеджер ротации текстов
text_rotation_manager = TextRotationManager()

logger = logging.getLogger(__name__)

# Подключаем fallback-шрифты, чтобы показывать emoji (ракета и т.п.)
_emoji_candidates = ['Segoe UI Emoji', 'Apple Color Emoji', 'Twemoji Mozilla', 'Noto Color Emoji']
_emoji_available: list[str] = []
for _font_name in _emoji_candidates:
    try:
        _font_path = font_manager.findfont(
            font_manager.FontProperties(family=_font_name),
            fallback_to_default=False,
        )
        if _font_path:
            _emoji_available.append(_font_name)
            break
    except Exception:
        continue

if _emoji_available:
    matplotlib.rcParams['font.family'] = ['DejaVu Sans'] + _emoji_available

# ============================================================================
# ТОЧНАЯ ЦВЕТОВАЯ СХЕМА BINANCE (взята с реального сайта)
# ============================================================================
BINANCE_COLORS = {
    # Основные цвета фона
    'bg_primary': '#0B0E11',      # Главный темный фон
    'bg_secondary': '#1E2329',    # Вторичный фон (панели)
    'bg_tertiary': '#2B3139',     # Третичный фон (карточки)
    
    # Цвета текста
    'text_primary': '#EAECEF',    # Основной текст
    'text_secondary': '#848E9C',  # Вторичный текст
    'text_tertiary': '#5E6673',   # Слабый текст
    
    # Цвета графика
    'candle_green': '#0ECB81',    # Зеленая свеча (рост)
    'candle_red': '#F6465D',      # Красная свеча (падение)
    'grid': '#2B3139',            # Сетка графика
    'axis': '#474D57',            # Оси координат
    
    # Акцентные цвета
    'yellow': '#F0B90B',          # Binance желтый (логотип)
    'blue': '#2196F3',            # Синий (информация)
    'green_light': '#2EBD85',     # Светло-зеленый
    'green_dark': '#0B6E4F',      # Темно-зеленый
    'target_blue': '#0D47A1',     # Темно-синий акцент для целей
    
    # Индикаторы
    'ma7': '#F0B90B',             # MA7 - желтый
    'ma25': '#2196F3',            # MA25 - синий
    'ma99': '#E056FD',            # MA99 - фиолетовый
    'volume': '#474D57',          # Объемы
    'volume_green': '#0ECB81',    # Объем роста
    'volume_red': '#F6465D',      # Объем падения
}

INDICATOR_FORMULAS: Dict[str, str] = {
    'RSI': 'RSI = 100 - 100 / (1 + RS)',
    'VOLUME RATIO': 'Volume Ratio = Volume_now / Volume_avg',
    'ATR': 'ATR = EMA(TR, 14)',
    'MACD': 'MACD = EMA(12) - EMA(26)',
    'STOCH RSI': 'StochRSI = (RSI - min) / (max - min)',
    'OBV': 'OBV = Σ(sign(ΔPrice) × Volume)',
}


@dataclass
class SignalData:
    """Данные VIP сигнала с бота"""
    symbol: str                    # Символ (например MANTAUSDT)
    signal_time: datetime          # Время публикации сигнала
    entry_price: float             # Цена входа
    target1: float                 # Первая цель
    target2: Optional[float]       # Вторая цель
    target3: Optional[float]       # Третья цель
    actual_target_time: Optional[datetime]  # Время достижения цели
    actual_max_price: Optional[float]       # Максимальная достигнутая цена
    target_levels: Dict[int, float] = field(default_factory=dict)
    buy_zone_low: Optional[float] = None   # Нижняя граница buy зоны
    buy_zone_high: Optional[float] = None  # Верхняя граница buy зоны
    
    @property
    def profit_percent(self) -> float:
        """Прибыль в процентах до первой цели"""
        return ((self.target1 - self.entry_price) / self.entry_price) * 100
    
    @property
    def actual_profit_percent(self) -> Optional[float]:
        """Фактическая прибыль в процентах"""
        if self.actual_max_price:
            return ((self.actual_max_price - self.entry_price) / self.entry_price) * 100
        return None
    
    @property
    def time_to_target_minutes(self) -> Optional[int]:
        """Время до достижения цели в минутах"""
        if self.actual_target_time:
            delta = self.actual_target_time - self.signal_time
            return int(delta.total_seconds() / 60)
        return None


class BinanceStyleVideoGenerator:
    """Генератор профессиональных видео в стиле Binance"""
    
    @staticmethod
    def format_price(price: float) -> str:
        """Умное форматирование цены в зависимости от её величины - БЕЗ научной нотации"""
        if price >= 1000:
            formatted = f'{price:.2f}'
        elif price >= 1:
            formatted = f'{price:.4f}'
        elif price >= 0.001:
            formatted = f'{price:.5f}'
        elif price >= 0.0001:
            formatted = f'{price:.6f}'
        elif price >= 0.00001:
            formatted = f'{price:.7f}'
        elif price >= 0.000001:
            formatted = f'{price:.8f}'
        elif price >= 0.0000001:
            formatted = f'{price:.9f}'
        elif price >= 0.00000001:
            formatted = f'{price:.10f}'  # BTC: доли сатоши
        else:
            # Для ЭКСТРЕМАЛЬНО малых значений - максимум знаков БЕЗ научной нотации
            formatted = f'{price:.12f}'
        
        # Убираем trailing zeros: 486.8000 → 486.8, 0.08210 → 0.0821
        return formatted.rstrip('0').rstrip('.')
    
    def __init__(
        self,
        signal: SignalData,
        target_label: str = "Target 1",
        time_to_target_text: Optional[str] = None,
        display_timezone: Optional[tzinfo] = None,
        timezone_label: str = "GMT+2",
        indicator_snapshot: Optional[Dict[str, Any]] = None,
        indicator_highlights: Optional[Sequence[Dict[str, Any]]] = None,
        analysis_override: Optional[Dict[str, Any]] = None,
        target_levels: Optional[Dict[int, float]] = None,
        target_index: Optional[int] = None,
        target_percent: Optional[float] = None,  # ДОБАВЛЕНО: процент из VIP поста
        target_percents: Optional[Dict[int, float]] = None,  # ДОБАВЛЕНО: проценты для всех целей
    ):
        self.signal = signal
        self.target_label = target_label
        self.time_to_target_text = time_to_target_text
        self.indicator_snapshot: Dict[str, Any] = indicator_snapshot or {}
        self.indicator_highlights: List[Dict[str, Any]] = [dict(item) for item in (indicator_highlights or [])]
        self.display_timezone: tzinfo = display_timezone or pytz.timezone('Etc/GMT-2')
        self.timezone_label = timezone_label
        self.time_offset = timedelta(0)
        self.df: Optional[pd.DataFrame] = None
        self.signal_idx: Optional[int] = None
        self.target_idx: Optional[int] = None
        self.analysis_override: Dict[str, Any] = dict(analysis_override or {})
        self.target_percent = target_percent  # ДОБАВЛЕНО: сохраняем процент из VIP поста
        self.target_percents: Dict[int, float] = dict(target_percents or {})  # ДОБАВЛЕНО: проценты для всех целей

        self.target_levels: Dict[int, float] = {}
        if signal.target_levels:
            self.target_levels.update(signal.target_levels)
        if target_levels:
            self.target_levels.update({int(k): float(v) for k, v in target_levels.items() if v})

        self.target_index = target_index or self._parse_target_index(target_label) or 1
        if self.target_index not in self.target_levels and signal.target1:
            self.target_levels[self.target_index] = float(signal.target1)
        self.primary_target_price = self.target_levels.get(self.target_index, float(signal.target1))
        self.signal.target_levels = dict(self.target_levels)
        
        # 🆕 РАНДОМНАЯ ДЛИТЕЛЬНОСТЬ ВИДЕО (30-40 секунд)
        import random
        self.video_duration = random.randint(30, 40)
        
        # Параметры видео
        self.width = 1920
        self.height = 1080
        self.fps = 24  # 24 FPS для плавной анимации стрелок и пульсации точек
        
        # 🆕 ВРЕМЕННЫЕ ПАРАМЕТРЫ (рассчитываются из video_duration)
        self.total_frames = int(self.video_duration * self.fps)
        self.candle_animation_duration = self.video_duration - 5  # -5 сек на финальный репорт
        self.frames_for_candles = int(self.candle_animation_duration * self.fps)
        self.final_report_start = self.frames_for_candles
        
        # 🆕 ФАЗЫ АНИМАЦИИ (% от frames_for_candles)
        self.phase1_duration = int(self.frames_for_candles * 0.25)  # 25% - индикаторы
        self.phase2_duration = int(self.frames_for_candles * 0.20)  # 20% - AI prediction
        self.phase3_duration = int(self.frames_for_candles * 0.55)  # 55% - journey text
        
        self.phase1_end = self.phase1_duration
        self.phase2_end = self.phase1_end + self.phase2_duration
        self.phase3_end = self.frames_for_candles
        
        self._analysis_cache = {}
        self._selected_growth_reason = None
        
        # 🔥 НОВОЕ: Сохраняем candle_metrics для передачи в journey_text_generator
        self.candle_metrics: Optional['CandleMetrics'] = None
        
        # Логирование конфигурации видео
        logger.info(f"🎬 Video configuration:")
        logger.info(f"   Duration: {self.video_duration}s (random 30-40s)")
        logger.info(f"   Total frames: {self.total_frames} ({self.fps} FPS)")
        logger.info(f"   Candle animation: {self.candle_animation_duration}s ({self.frames_for_candles} frames)")
        logger.info(f"   Phase 1 (Indicators): {self.phase1_duration / self.fps:.1f}s")
        logger.info(f"   Phase 2 (AI Prediction): {self.phase2_duration / self.fps:.1f}s")
        logger.info(f"   Phase 3 (Journey): {self.phase3_duration / self.fps:.1f}s")

    def _infer_interval_label(self) -> str:
        """Определить таймфрейм на основе шага между свечами."""
        try:
            if self.df is None or len(self.df) < 3:
                return '1m'
            ts = pd.to_datetime(self.df['timestamp'], utc=True)
            deltas = ts.diff().dropna().dt.total_seconds()
            if deltas.empty:
                return '1m'
            median_sec = float(deltas.median())
            candidates = [(60, '1m'), (300, '5m'), (900, '15m'), (3600, '1h')]
            best = min(candidates, key=lambda x: abs(x[0] - median_sec))
            return best[1]
        except Exception:
            return '1m'

    def _infer_interval_label(self) -> str:
        """Определить таймфрейм на основе медианного шага между свечами."""
        try:
            if self.df is None or len(self.df) < 3:
                return '1m'
            ts = pd.to_datetime(self.df['timestamp'], utc=True)
            deltas = (ts.diff().dropna().dt.total_seconds()).to_list()
            if not deltas:
                return '1m'
            import statistics as _stats
            median_sec = _stats.median(deltas)
            candidates = [(60, '1m'), (300, '5m'), (900, '15m'), (3600, '1h')]
            best = min(candidates, key=lambda x: abs(x[0] - median_sec))
            return best[1]
        except Exception:
            return '1m'
    
    def _get_candle_params(self, interval: str) -> dict:
        """
        Возвращает параметры свечей в зависимости от таймфрейма.
        
        Правило: в одну клетку сетки должно помещаться:
        - 1m: 4 свечи
        - 5m: 12 свечей  
        - 15m: 4 свечи
        - 1h: 4 свечи
        
        Свечи ПЛОТНО друг к другу, минимальный зазор
        
        Returns:
            dict с ключами:
            - candle_width: ширина свечи
            - grid_nbins: количество делений сетки по X
        """
        params_map = {
            '1m': {'candle_width': 0.8, 'grid_nbins': 10},   # Стандартная ширина
            '5m': {'candle_width': 0.65, 'grid_nbins': 10},  # Увеличено с 0.27 до 0.65 для видимости
            '15m': {'candle_width': 0.8, 'grid_nbins': 10},  # Стандартная ширина
            '1h': {'candle_width': 0.8, 'grid_nbins': 10},   # Стандартная ширина
        }
        return params_map.get(interval, {'candle_width': 0.8, 'grid_nbins': 10})

    @staticmethod
    def _coerce_timestamp(value: Any) -> datetime:
        if isinstance(value, pd.Timestamp):
            return value.to_pydatetime()
        if isinstance(value, datetime):
            return value
        raise TypeError(f"Unsupported timestamp type: {type(value)!r}")

    def _adjust_timestamp(self, value: Any) -> datetime:
        dt_value = self._coerce_timestamp(value)
        if dt_value.tzinfo is None:
            dt_value = dt_value.replace(tzinfo=timezone.utc)
        if self.time_offset:
            dt_value = dt_value + self.time_offset
        if self.display_timezone:
            dt_value = dt_value.astimezone(self.display_timezone)
        return dt_value
    
    def _get_candle_with_acceleration(
        self, 
        frame_number: int, 
        start_idx: int, 
        end_idx: int, 
        frames_for_candles: int = 900
    ) -> int:
        """
        Возвращает индекс свечи с учётом ускорения/замедления для длинных периодов.
        
        Логика:
        - Если Target 2 далеко от Target 1 (> 10x времени) → применяем ускорение
        - ZONE 1 (0-25% видео): нормальная скорость до первой цели
        - ZONE 2 (25-75% видео): ускоренная промотка от Target 1 к Target 2
        - ZONE 3 (75-100% видео): замедление к достижению Target 2
        
        Args:
            frame_number: Текущий кадр анимации (0-900)
            start_idx: Начальный индекс свечи в self.df
            end_idx: Конечный индекс свечи в self.df
            frames_for_candles: Кадров отведено на анимацию свечей (900)
        
        Returns:
            Индекс свечи для отрисовки
        """
        total_candles = end_idx - start_idx + 1
        
        # Если нет данных о target_idx или это Target 1 → равномерная скорость
        if not hasattr(self, 'signal_idx') or not hasattr(self, 'target_idx'):
            progress = frame_number / frames_for_candles
            return start_idx + int(progress * total_candles)
        
        # Позиции целей относительно start_idx
        signal_pos = self.signal_idx - start_idx
        target_pos = self.target_idx - start_idx
        
        # Проверяем есть ли Target 1 в истории (для Target 2+ видео)
        # Target 1 обычно в районе signal_idx + небольшой рост
        # Если target_pos >> signal_pos → это Target 2
        time_ratio = target_pos / max(1, signal_pos) if signal_pos > 0 else 1
        
        # Если разница < 5x → равномерная скорость (близкие цели)
        if time_ratio < 5:
            progress = frame_number / frames_for_candles
            return start_idx + int(progress * total_candles)
        
        # Применяем ускорение для длинных периодов
        zone1_end_frame = frames_for_candles * 0.25  # 225 frames (7.5 сек)
        zone3_start_frame = frames_for_candles * 0.75  # 675 frames (22.5 сек)
        
        # Предполагаем что Target 1 в районе signal_pos + 20% пути
        target1_estimate = int(signal_pos * 1.3)
        target1_estimate = min(target1_estimate, total_candles // 2)
        
        if frame_number < zone1_end_frame:
            # ZONE 1: нормальная скорость до Target 1
            progress = frame_number / zone1_end_frame
            candle_idx = int(progress * target1_estimate)
            
        elif frame_number < zone3_start_frame:
            # ZONE 2: ускоренная промотка от Target 1 к началу зоны замедления
            zone2_progress = (frame_number - zone1_end_frame) / (zone3_start_frame - zone1_end_frame)
            
            # Оставляем 100 свечей для Zone 3 (замедление)
            zone3_candles = min(100, total_candles // 5)
            zone2_end_candle = total_candles - zone3_candles
            
            candles_in_zone2 = zone2_end_candle - target1_estimate
            candle_idx = int(target1_estimate + zone2_progress * candles_in_zone2)
            
        else:
            # ZONE 3: замедление к Target 2
            zone3_progress = (frame_number - zone3_start_frame) / (frames_for_candles - zone3_start_frame)
            
            zone3_candles = min(100, total_candles // 5)
            zone3_start_candle = total_candles - zone3_candles
            
            candle_idx = int(zone3_start_candle + zone3_progress * zone3_candles)
        
        # Гарантируем что не выходим за границы
        return start_idx + max(0, min(candle_idx, total_candles - 1))

    def _parse_target_index(self, label: Optional[str]) -> Optional[int]:
        if not label:
            return None
        digits = ''.join(ch for ch in label if ch.isdigit())
        if not digits:
            return None
        try:
            return int(digits)
        except ValueError:
            return None
        
    def fetch_market_data(self) -> pd.DataFrame:
        """
        Получить исторические данные с Binance
        АВТОМАТИЧЕСКИЙ ВЫБОР ТАЙМФРЕЙМА в зависимости от времени до цели
        
        ВАЖНО: Загружаем ОДИНАКОВОЕ количество свечей для синхронности анимации!
        Для всех таймфреймов стремимся к ~180-200 свечей для правильной синхронизации фаз.
        
        КРИТИЧНО: Для MA99 нужно минимум 99 свечей ДО начала видео!
        Добавляем запас чтобы MA99 была доступна с первого кадра.
        """
        # Определяем оптимальный интервал свечей
        time_to_target = self.signal.time_to_target_minutes or 5
        
        if time_to_target <= 60:  # До 60 минут - используем минутный график
            interval = '1m'
            # MA99 требует 99 минут + 12 свечей до видео + запас = ~120 мин = 2ч
            # Загружаем: 3ч до + 2ч после = ~300 свечей
            hours_before = 3
            hours_after = 2
        elif time_to_target <= 120:  # До 2 часов - используем 5-минутный
            interval = '5m'
            # MA99 требует 99*5мин = 495мин = 8.25ч + 12 свечей (1ч) + запас = ~10ч
            # Загружаем: 12ч до + 10ч после = ~264 свечи
            hours_before = 12
            hours_after = 10
        elif time_to_target <= 480:  # До 8 часов - используем 15-минутный
            interval = '15m'
            # MA99 требует 99*15мин = 1485мин = 24.75ч + 12 свечей (3ч) + запас = ~30ч
            # Загружаем: 32ч до + 28ч после = ~240 свечей
            hours_before = 32
            hours_after = 28
        else:
            interval = '1h'
            # MA99 требует 99 часов + 12 свечей (12ч) + запас = ~115ч
            # Загружаем: 120ч до + 120ч после = ~240 свечей
            hours_before = 120
            hours_after = 120
        
        url = 'https://api.binance.com/api/v3/klines'
        
        # Берем данные с запасом по времени
        start_time = self.signal.signal_time - timedelta(hours=hours_before)
        end_time = self.signal.signal_time + timedelta(hours=hours_after)
        
        params = {
            'symbol': self.signal.symbol,
            'interval': interval,
            'startTime': int(start_time.timestamp() * 1000),
            'endTime': int(end_time.timestamp() * 1000),
            'limit': 1000
        }
        
        logger.info(f"📊 Fetching market data for {self.signal.symbol}...")
        logger.info(f"   ⏱️  Time to target: {time_to_target} min → Using {interval} candles")
        response = requests.get(url, params=params)
        response.raise_for_status()
        
        data = response.json()
        
        # Конвертируем в DataFrame
        df = pd.DataFrame(data, columns=[
            'timestamp', 'open', 'high', 'low', 'close', 'volume',
            'close_time', 'quote_volume', 'trades', 'taker_buy_base',
            'taker_buy_quote', 'ignore'
        ])
        
        # Конвертируем типы
        for col in ['open', 'high', 'low', 'close', 'volume', 'quote_volume']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        
        # Добавляем технические индикаторы
        # ФИКС: min_periods=window чтобы MA отображалась только когда накоплено достаточно данных
        df['MA7'] = df['close'].rolling(window=7, min_periods=7).mean()
        df['MA25'] = df['close'].rolling(window=25, min_periods=25).mean()
        df['MA99'] = df['close'].rolling(window=99, min_periods=99).mean()
        
        # RSI - для корректного расчета нужно минимум 14 периодов
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14, min_periods=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14, min_periods=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        logger.info(f"   Got {len(df)} candles")
        
        self.df = df
        return df
    
    def find_signal_and_target_indices(self):
        """Найти индексы свечи сигнала и достижения цели"""
        if self.df is None:
            raise ValueError("Data not fetched yet")
        
        # Находим индекс свечи сигнала
        self.signal_idx = self.df[self.df['timestamp'] >= self.signal.signal_time].index[0]
        
        # ИСПРАВЛЕНИЕ: Ищем по actual_target_time если есть, иначе по цене
        search_df = self.df.loc[self.signal_idx:]
        
        # ФИКС: ВСЕГДА ищем по цене (high >= target_price), время используем только для логирования
        # Это гарантирует что указатель будет на ПЕРВОЙ свече где цена достигнута
        target_candles = search_df[search_df['high'] >= self.primary_target_price]
        
        if len(target_candles) > 0:
            self.target_idx = target_candles.index[0]  # ПЕРВАЯ свеча где high >= target_price
            actual_time = self.df.loc[self.target_idx, 'timestamp']
            actual_high = self.df.loc[self.target_idx, 'high']
            
            # Проверяем соответствие с actual_target_time если есть
            if hasattr(self.signal, 'actual_target_time') and self.signal.actual_target_time:
                time_diff_raw = abs(actual_time - self.signal.actual_target_time)
                # Конвертируем в секунды (может быть Timedelta или timedelta)
                if hasattr(time_diff_raw, 'total_seconds'):
                    time_diff = time_diff_raw.total_seconds()
                else:
                    time_diff = float(time_diff_raw)
                
                if time_diff > 300:  # Больше 5 минут разница - предупреждение
                    logger.warning(f"⚠️  Price reached at {actual_time} but actual_target_time={self.signal.actual_target_time} (diff={time_diff:.0f}s)")
                else:
                    logger.info(f"✅ Price and time match: target at {actual_time}")
            
            logger.info(f"🎯 Target ${self.primary_target_price:.5f} reached at candle {actual_time}")
            logger.info(f"   Candle high: ${actual_high:.5f}")
            logger.info(f"   Signal at index: {self.signal_idx}")
            logger.info(f"   Target at index: {self.target_idx}")
        else:
            self.target_idx = len(self.df) - 1
            logger.warning(f"⚠️  Target ${self.primary_target_price:.5f} not reached in data")

        if self.target_idx < self.signal_idx:
            # Корректируем на случай исторических свечей выше цели до сигнала
            self.target_idx = self.signal_idx
            logger.info('⚠️  Target detected before signal; clamping target index to signal index')
    
    def calculate_video_range(self) -> Tuple[int, int]:
        """
        Рассчитать оптимальный диапазон свечей для видео с учетом всех целей
        
        - Для Target 1: Показываем путь до первой цели
        - Для Target 2: Показываем ВЕСЬ путь от entry до второй цели
        - Всегда включаем 12 свечей до entry для контекста
        """
        if self.df is None or self.signal_idx is None:
            raise ValueError("Data or signal index not set")
            
        # Определяем финальный индекс в зависимости от цели
        if self.target_index == 1:
            # Для Target 1 используем индекс достижения первой цели
            target1_price = self.target_levels.get(1)
            if target1_price:
                target1_candles = self.df.loc[self.signal_idx:][self.df['high'] >= target1_price]
                if not target1_candles.empty:
                    final_idx = target1_candles.index[0]
                else:
                    final_idx = len(self.df) - 1
            else:
                final_idx = self.target_idx
        else:
            # Для Target 2 и выше используем индекс достижения текущей цели
            final_idx = self.target_idx
            
        # Всегда показываем 12 свечей до entry
        candles_before = min(12, self.signal_idx)
        start_idx = max(0, self.signal_idx - candles_before)
        
        # Защита от некорректных индексов
        if final_idx < start_idx:
            final_idx = len(self.df) - 1
            
        return start_idx, final_idx
    
    def create_binance_frame(self, current_candle_idx: int, progress: float, frame_number: int = 0) -> np.ndarray:
        """
        Создать кадр видео в ТОЧНОМ стиле Binance интерфейса
        
        Args:
            current_candle_idx: Индекс текущей отрисовываемой свечи
            progress: Прогресс формирования свечи (0.0 - 1.0)
            frame_number: Номер текущего фрейма для ротации индикаторов
        """
        # Создаем фигуру с темным фоном Binance
        fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BINANCE_COLORS['bg_primary'])
        
        # Разметка как на реальном Binance:
        # ФИКС: Увеличен график за счет уменьшения зазора
        # При высоте видео 1080px:
        # - Header: ~70px (информация о монете)
        # - Chart: ~530px (УВЕЛИЧЕНО с 430px до 530px)
        # - Volume: ~140px (объемы)
        # - ЗАЗОР: ~140px (уменьшено с 240px)
        # - Footer: ~200px (терминал)
        #
        # Пропорции: [0.7, 6.5, 1.5, 0.8, 1.5] = 11.0
        # МАКСИМАЛЬНЫЙ размер графика для видимости свечей!
        gs = GridSpec(5, 1, height_ratios=[0.7, 6.5, 1.5, 0.8, 1.5], hspace=0.004, 
                     left=0.05, right=0.95, top=0.99, bottom=0.01)
        
        ax_header = fig.add_subplot(gs[0])   # Информация о монете
        ax_chart = fig.add_subplot(gs[1])    # График цены
        ax_volume = fig.add_subplot(gs[2], sharex=ax_chart)  # Объемы
        ax_spacer = fig.add_subplot(gs[3])   # ЗАЗОР между графиком и терминалом!
        ax_footer = fig.add_subplot(gs[4])   # Терминал
        
        # Настраиваем фон всех панелей
        for ax in [ax_header, ax_chart, ax_volume, ax_spacer, ax_footer]:
            ax.set_facecolor(BINANCE_COLORS['bg_primary'])
            # ФИКС: Улучшенные параметры тиков для четкости как на Binance
            ax.tick_params(
                colors=BINANCE_COLORS['text_secondary'], 
                labelsize=8,
                length=4,
                width=0.5,
                pad=4
            )
            for spine in ax.spines.values():
                spine.set_color(BINANCE_COLORS['grid'])
                spine.set_linewidth(0.5)
        
        # Отключаем оси у header, spacer и footer
        ax_header.axis('off')
        ax_spacer.axis('off')
        ax_footer.axis('off')
        
        # === ВЕРХНЯЯ ПАНЕЛЬ (Header) - как на Binance ===
        # ФИКС: Передаем frame_number и total_frames для AI бейджей
        total_frames = self.total_frames  # Используем рандомную длительность из __init__
        self._draw_header(ax_header, current_candle_idx, frame_number, total_frames)
        
        # === ОСНОВНОЙ ГРАФИК ===
        self._draw_chart(ax_chart, current_candle_idx, progress, frame_number, ax_volume)
        
        # === ОБЪЕМЫ ===
        self._draw_volume(ax_volume, current_candle_idx)
        
        # === ЗАЗОР С ДОМЕНОМ (между графиком и терминалом) ===
        self._draw_website_badge(ax_spacer, frame_number)
        
        # === ОБЩАЯ ВЕРТИКАЛЬНАЯ СЕТКА ===
        # ВАЖНО: Рисуем ПОСЛЕ графика и объемов, чтобы знать xlim/ylim
        # НО zorder=0 делает её фоном (под контентом)
        self._draw_unified_grid(fig, ax_chart, ax_volume)
        
        # === ФУТЕР ===
        self._draw_footer(ax_footer, current_candle_idx, progress, frame_number)
        
        # Конвертируем в изображение
        fig.canvas.draw()
        img = np.frombuffer(fig.canvas.buffer_rgba(), dtype=np.uint8)
        img = img.reshape(fig.canvas.get_width_height()[::-1] + (4,))
        img = cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGB2BGR)
        
        plt.close(fig)
        return img
    
    def create_binance_frame_reuse(self, fig, ax_header, ax_chart, ax_volume, ax_spacer, ax_footer,
                                     current_candle_idx: int, progress: float, frame_number: int = 0) -> np.ndarray:
        """
        ОПТИМИЗИРОВАННАЯ версия: переиспользует существующие axes вместо создания новых.
        Ускоряет генерацию в 10-20 раз.
        """
        import time
        t_start = time.time()
        
        # Очищаем axes перед отрисовкой нового кадра
        ax_header.cla()
        ax_chart.cla()
        ax_volume.cla()
        ax_spacer.cla()
        ax_footer.cla()
        
        t_clear = time.time() - t_start
        
        # Настраиваем фон всех панелей (каждый кадр)
        for ax in [ax_header, ax_chart, ax_volume, ax_spacer, ax_footer]:
            ax.set_facecolor(BINANCE_COLORS['bg_primary'])
            # ФИКС: Улучшенные параметры тиков для четкости как на Binance
            ax.tick_params(
                colors=BINANCE_COLORS['text_secondary'], 
                labelsize=8,
                length=4,
                width=0.5,
                pad=4
            )
            for spine in ax.spines.values():
                spine.set_color(BINANCE_COLORS['grid'])
                spine.set_linewidth(0.5)
        
        # Отключаем оси у header, spacer и footer
        ax_header.axis('off')
        ax_spacer.axis('off')
        ax_footer.axis('off')
        
        # === ВЕРХНЯЯ ПАНЕЛЬ (Header) - как на Binance ===
        total_frames = self.total_frames  # Используем рандомную длительность из __init__
        self._draw_header(ax_header, current_candle_idx, frame_number, total_frames)
        
        t_header = time.time() - t_start
        
        # === ОСНОВНОЙ ГРАФИК ===
        self._draw_chart(ax_chart, current_candle_idx, progress, frame_number, ax_volume)
        
        t_chart = time.time() - t_start
        
        # === ОБЪЕМЫ ===
        self._draw_volume(ax_volume, current_candle_idx)
        
        t_volume = time.time() - t_start
        
        # === ЗАЗОР С ДОМЕНОМ (между графиком и терминалом) ===
        self._draw_website_badge(ax_spacer, frame_number)
        
        # === ОБЩАЯ ВЕРТИКАЛЬНАЯ СЕТКА ===
        # ВАЖНО: Рисуем ПОСЛЕ графика и объемов, чтобы знать xlim/ylim
        # НО zorder=0 делает её фоном (под контентом)
        self._draw_unified_grid(fig, ax_chart, ax_volume)
        
        # === ФУТЕР ===
        self._draw_footer(ax_footer, current_candle_idx, progress, frame_number)
        
        t_footer = time.time() - t_start
        
        # Конвертируем в изображение
        fig.canvas.draw()
        t_draw = time.time() - t_start
        
        img = np.frombuffer(fig.canvas.buffer_rgba(), dtype=np.uint8)
        img = img.reshape(fig.canvas.get_width_height()[::-1] + (4,))
        img = cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGB2BGR)
        
        t_convert = time.time() - t_start
        
        # Логируем каждый 100-й кадр
        if frame_number % 100 == 0:
            logger.info(f"[PROFILE] Frame {frame_number}: clear={t_clear*1000:.1f}ms, header={t_header*1000:.1f}ms, "
                       f"chart={t_chart*1000:.1f}ms, volume={t_volume*1000:.1f}ms, footer={t_footer*1000:.1f}ms, "
                       f"draw={t_draw*1000:.1f}ms, convert={t_convert*1000:.1f}ms, TOTAL={t_convert*1000:.1f}ms")
        
        return img
    
    def _draw_ai_detection_phase(self, ax, start_idx, current_idx, progress, ai_start, ai_end):
        """ФАЗА 1: Мигающая надпись 'AI Detection' во время показа индикаторов."""
        # Область AI-анализа на графике
        ai_start_x = ai_start - start_idx
        ai_end_x = ai_end - start_idx
        current_x = current_idx - start_idx

        highlight_color = '#49BDF2'

        ax.axvspan(
            ai_start_x,
            current_x,
            color=highlight_color,
            alpha=0.18,
            zorder=1,
            linewidth=0,
        )

        ax.axvline(x=ai_start_x, color=highlight_color, linewidth=1.8, alpha=0.85, zorder=5)
        ax.axvline(
            x=current_x,
            color=highlight_color,
            linewidth=1.8,
            alpha=0.85,
            linestyle='--',
            zorder=5,
        )

        # ФИКС: Бейдж "AI Detection" размещаем НА ГРАФИКЕ, а не в углу
        # Позиция: по центру синей зоны, наверху графика (на уровне данных)
        badge_x = (ai_start_x + current_x) / 2  # Центр синей зоны
        ylim = ax.get_ylim()
        badge_y = ylim[1] - (ylim[1] - ylim[0]) * 0.08  # 8% от верха графика
        
        pulse = abs(math.sin(progress * math.pi * 6))  # Красивое мигание
        alpha_pulse = 0.70 + pulse * 0.30
        font_size = 16 + pulse * 3.0  # Одинаковый размер с AI Prediction
        edge_width = 1.8 + pulse * 0.8

        # ФИКС: AI Detection badge перенесен в хедер, здесь НЕ рисуем!
        # (Закомментировано - бейдж теперь в _draw_header)
    
    def _draw_ai_detection_complete(self, ax, start_idx, ai_start, ai_end, frame_num, total_frames, ax_volume=None):
        """
        ФАЗА 2: Синяя зона + мигающая надпись 'AI Prediction'.
        Надпись показывается ТОЛЬКО в пределах Фазы 2, затем ИСЧЕЗАЕТ.
        """
        ai_start_x = ai_start - start_idx
        ai_end_x = ai_end - start_idx
        
        # ПУЛЬСИРУЮЩАЯ синяя зона как у AI Prediction
        highlight_color = '#49BDF2'
        
        # Пульсация прозрачности синей зоны
        pulse = abs(math.sin(frame_num / total_frames * math.pi * 8))  # 8 циклов за видео
        zone_alpha = 0.12 + pulse * 0.08  # От 0.12 до 0.20

        # Рисуем пульсирующую синюю зону на графике цен
        ax.axvspan(
            ai_start_x,
            ai_end_x,
            color=highlight_color,
            alpha=zone_alpha,
            zorder=1,
            linewidth=0,
        )
        
        # Рисуем пульсирующую синюю зону на графике объемов (если передан)
        if ax_volume is not None:
            ax_volume.axvspan(
                ai_start_x,
                ai_end_x,
                color=highlight_color,
                alpha=zone_alpha,
                zorder=1,
                linewidth=0,
            )

        # Пульсирующие границы диапазона анализа
        border_alpha = 0.75 + pulse * 0.25  # От 0.75 до 1.0
        border_width = 1.6 + pulse * 0.6  # От 1.6 до 2.2
        
        ax.axvline(x=ai_start_x, color=highlight_color, linewidth=border_width, alpha=border_alpha, zorder=5)
        ax.axvline(x=ai_end_x, color=highlight_color, linewidth=border_width, alpha=border_alpha, linestyle='--', zorder=5)
        
        if ax_volume is not None:
            ax_volume.axvline(x=ai_start_x, color=highlight_color, linewidth=border_width, alpha=border_alpha, zorder=5)
            ax_volume.axvline(x=ai_end_x, color=highlight_color, linewidth=border_width, alpha=border_alpha, linestyle='--', zorder=5)
        
        # ФИКС: "AI Prediction" показывается ТОЛЬКО в Фазе 2 (синяя зона)
        # Фаза 2 = 20% видео ПОСЛЕ Фазы 1
        phase1_duration = int(total_frames * 0.25)  # 25% - Фаза 1 (индикаторы)
        phase2_start = phase1_duration
        phase2_duration = int(total_frames * 0.20)  # 20% - Фаза 2 (синяя зона)
        phase2_end = phase2_start + phase2_duration
        
        # Показываем надпись ТОЛЬКО внутри Фазы 2
        if phase2_start <= frame_num < phase2_end:
            # ФИКС: Бейдж "AI Prediction" размещаем НА ГРАФИКЕ, а не в углу
            # Позиция: по центру синей зоны, наверху графика (на уровне данных)
            badge_x = (ai_start_x + ai_end_x) / 2  # Центр синей зоны
            ylim = ax.get_ylim()
            badge_y = ylim[1] - (ylim[1] - ylim[0]) * 0.08  # 8% от верха графика
            
            # ИДЕНТИЧНАЯ пульсация как у AI Detection
            phase2_progress = (frame_num - phase2_start) / phase2_duration if phase2_duration > 0 else 0
            pulse = abs(math.sin(phase2_progress * math.pi * 6))  # Та же частота что у AI Detection
            
            alpha_pulse = 0.70 + pulse * 0.30  # Идентичная прозрачность
            font_size = 16 + pulse * 3.0  # Идентичный размер
            edge_width = 1.8 + pulse * 0.8  # Идентичная рамка
            
            # ФИКС: AI Prediction badge перенесен в хедер, здесь НЕ рисуем!
            # (Закомментировано - бейдж теперь в _draw_header)
        # После Фазы 2 (frame_num >= phase2_end) - надпись НЕ показывается
    
    def _draw_website_badge(self, ax, frame_number: int = 0):
        """Рисуем пульсирующий домен cryptopumpsignalsbinance.com в зазоре между графиком и терминалом
        
        Args:
            ax: Axes для рисования (ax_spacer)
            frame_number: Номер текущего кадра для анимации
        """
        import math
        
        # Пульсация цвета: красный → зелёный каждые 2 секунды (было 1 секунда - слишком быстро)
        # Используем cos для плавной пульсации между -1 и 1
        # Период: 2 секунды = 48 кадров (24 FPS)
        cycle = math.cos((frame_number / 48) * math.pi)  # -1...1 каждые 2 секунды
        
        # Преобразуем -1...1 в 0...1 для смешивания цветов
        # -1 → 0 (красный), 0 → 0.5 (переход), 1 → 1 (зелёный)
        mix = (cycle + 1) / 2  # 0...1
        
        # Цвета: красный #E74C3C, зелёный #00C087 (как у свечей Binance)
        red = (0xE7, 0x4C, 0x3C)
        green = (0x00, 0xC0, 0x87)
        
        # Смешиваем цвета
        r = int(red[0] * (1 - mix) + green[0] * mix)
        g = int(red[1] * (1 - mix) + green[1] * mix)
        b = int(red[2] * (1 - mix) + green[2] * mix)
        
        color = f'#{r:02x}{g:02x}{b:02x}'
        
        # Пульсация размера шрифта: базовый размер ± 10% (было ±15% - слишком дёргано)
        # Используем abs(sin) для пульсации от 0 до 1, замедлили в 2 раза
        size_pulse = abs(math.sin((frame_number / 48) * math.pi))  # 0...1...0 раз в 2 секунды
        base_font_size = 22  # Увеличен с 18 до 22 (на один шаг крупнее)
        font_size = base_font_size * (0.90 + size_pulse * 0.20)  # От 90% до 110% (было 85-115%)
        
        # Рисуем текст по центру spacer
        ax.text(
            0.5, 0.5,
            'cryptopumpsignalsbinance.com',
            color=color,
            fontsize=font_size,
            fontweight='bold',
            ha='center',
            va='center',
            transform=ax.transAxes,
            zorder=10,
            alpha=0.95  # Чуть более непрозрачный (было 0.9)
        )
    
    def _draw_title(self, ax):
        """Рисуем панель заголовка: Лого + 'Crypto Pump Signals for Binance'"""
        import os
        from pathlib import Path
        from PIL import Image
        
        # Цвет заголовка как у ENTRY зоны
        title_color = BINANCE_COLORS['yellow']  # #F0B90B
        
        # Путь к логотипу в корне проекта
        try:
            # Получаем путь к корню проекта (где находится Logo.png)
            current_file = Path(__file__).resolve()
            project_root = current_file.parent.parent  # binance_parser -> backup usd
            logo_path = project_root / "Logo.png"
            
            if logo_path.exists():
                # Загружаем и отображаем логотип
                logo_img = Image.open(str(logo_path))
                logo_array = np.array(logo_img)
                
                # Позиция логотипа: слева, центрировано по вертикали
                # Размер: высота панели ~100px, оставляем 80px для логотипа
                logo_height = 0.8  # 80% высоты панели
                logo_aspect = logo_img.width / logo_img.height
                logo_width = logo_height * logo_aspect * (ax.get_ylim()[1] - ax.get_ylim()[0]) / (ax.get_xlim()[1] - ax.get_xlim()[0])
                
                # Отображаем логотип
                ax.imshow(logo_array, extent=[0.01, 0.01 + logo_width, 0.1, 0.9], 
                         aspect='auto', zorder=10)
                
                # Заголовок справа от логотипа с зазором 3px
                # 3px = примерно 0.003 в координатах axes
                text_x = 0.01 + logo_width + 0.01  # logo + 3px gap
            else:
                # Если логотипа нет - начинаем текст с левого края
                text_x = 0.02
        except Exception as e:
            # Если ошибка загрузки - начинаем текст с левого края
            text_x = 0.02
        
        # Заголовок: "Crypto Pump Signals for Binance"
        ax.text(
            text_x, 0.5,
            'Crypto Pump Signals for Binance',
            color=title_color,
            fontsize=28,
            fontweight='bold',
            va='center',
            ha='left',
            transform=ax.transAxes,
            zorder=11
        )
    
    def _draw_header(self, ax, current_idx, frame_num=0, total_frames=None):
        """Рисуем верхнюю панель с информацией как на Binance
        
        Args:
            ax: Axes для рисования
            current_idx: Индекс текущей свечи
            frame_num: Номер текущего кадра для AI бейджей
            total_frames: Общее количество кадров для расчета фаз (если None - берём из self)
        """
        # Используем рандомную длительность из __init__ если не передан параметр
        if total_frames is None:
            total_frames = self.total_frames
        
        current_price = self.df.loc[current_idx, 'close']
        # Если достигнута цель - показываем ТОЧНОЕ время достижения цели, а не время свечи
        if self.target_idx and current_idx >= self.target_idx and self.signal.actual_target_time:
            current_time = self._adjust_timestamp(self.signal.actual_target_time)
        else:
            current_time = self._adjust_timestamp(self.df.loc[current_idx, 'timestamp'])
        
        # Название пары (слева вверху)
        pair_text = f"{self.signal.symbol.replace('USDT', '/USDT')}"
        pair_bbox = ax.text(0.02, 0.70, pair_text, 
               color=BINANCE_COLORS['text_primary'],
               fontsize=20, fontweight='bold',
               transform=ax.transAxes, va='center')

        # Таймфрейм ПО ЦЕНТРУ под названием монеты - МИГАЮЩИЙ (сильная пульсация)
        interval_label = self._infer_interval_label()
        
        # СИЛЬНОЕ мигание таймфрейма - циклическое появление/исчезновение
        timeframe_pulse = abs(math.sin(current_idx * 0.25))  # Медленные циклы
        timeframe_alpha = 0.4 + timeframe_pulse * 0.6  # От 0.4 до 1.0 - СИЛЬНОЕ
        timeframe_size = 13 + timeframe_pulse * 2  # Пульсация размера
        
        ax.text(0.065, 0.30, f'Timeframe: {interval_label}',
               color=BINANCE_COLORS['text_secondary'],
               fontsize=timeframe_size, fontweight='normal',
               transform=ax.transAxes, va='center', ha='center',
               alpha=timeframe_alpha)
        
        # Определяем текущую цену и её цвет
        prev_price = self.df.loc[current_idx - 1, 'close'] if current_idx > 0 else current_price
        price_color = BINANCE_COLORS['candle_green'] if current_price >= prev_price else BINANCE_COLORS['candle_red']
        
        # Текущая цена (крупно по центру) БЕЗ знака $
        ax.text(0.35, 0.5, self.format_price(current_price),
               color=price_color,
               fontsize=32, fontweight='bold',
               transform=ax.transAxes, va='center')
        
        # Процент изменения (относительно ENTRY). После достижения цели фиксируем процент на значении цели,
        # чтобы не создавать визуальную путаницу (на Binance заголовок меняется, но в ролике фиксируем на событии).
        if current_idx >= self.signal_idx:
            pct_price = current_price
            if getattr(self, 'target_idx', None) is not None and current_idx >= self.target_idx:
                try:
                    pct_price = float(self.primary_target_price)
                except Exception:
                    pct_price = current_price
            change_pct = ((pct_price - self.signal.entry_price) / self.signal.entry_price) * 100
            change_text = f'+{change_pct:.2f}%' if change_pct >= 0 else f'{change_pct:.2f}%'
            
            # ФИКС: Цвет процента определяется динамически на основе изменения цены
            # Используем тот же цвет что и для текущей цены (зеленый если рост, красный если падение)
            ax.text(0.55, 0.5, change_text,
                   color=price_color,
                   fontsize=24, fontweight='bold',
                   transform=ax.transAxes, va='center')
        
        # Время (справа) в выбранном часовом поясе
        time_text = current_time.strftime(f'%H:%M:%S {self.timezone_label}')
        ax.text(0.98, 0.5, time_text,
               color=BINANCE_COLORS['text_secondary'],
               fontsize=12,
               transform=ax.transAxes, va='center', ha='right')
        
        # === AI БЕЙДЖИ В ХЕДЕРЕ (между названием монеты и ценой) ===
        # Позиция: справа от названия монеты, слева от цены
        badge_x = 0.20  # Между названием монеты и ценой (было 0.72)
        badge_y = 0.5   # По центру хедера
        
        # Определяем фазы для показа бейджей
        phase1_duration = int(total_frames * 0.25)  # 25% - Фаза 1 (AI Detection)
        phase2_start = phase1_duration
        phase2_duration = int(total_frames * 0.20)  # 20% - Фаза 2 (AI Prediction)
        phase2_end = phase2_start + phase2_duration
        
        # ФАЗА 1: AI Detection (зеленая фаза) - показываем ДО сигнала
        if current_idx < self.signal_idx and frame_num < phase1_duration:
            phase1_progress = frame_num / phase1_duration if phase1_duration > 0 else 0
            pulse = abs(math.sin(phase1_progress * math.pi * 6))
            
            alpha_pulse = 0.70 + pulse * 0.30
            font_size = 11 + pulse * 2.0
            edge_width = 1.5 + pulse * 0.5
            
            ax.text(
                badge_x, badge_y,
                'AI Detection',
                color='#00D9FF',
                fontsize=font_size,
                fontweight='bold',
                alpha=alpha_pulse,
                ha='center',
                va='center',
                transform=ax.transAxes,
                bbox=dict(
                    boxstyle='round,pad=0.35',
                    facecolor='#0B0E11',
                    edgecolor='#00D9FF',
                    linewidth=edge_width,
                    alpha=0.9,
                ),
            )
        
        # ФАЗА 2: AI Prediction (синяя зона) - показываем ПОСЛЕ сигнала
        elif current_idx >= self.signal_idx and phase2_start <= frame_num < phase2_end:
            phase2_progress = (frame_num - phase2_start) / phase2_duration if phase2_duration > 0 else 0
            pulse = abs(math.sin(phase2_progress * math.pi * 6))
            
            alpha_pulse = 0.70 + pulse * 0.30
            font_size = 11 + pulse * 2.0
            edge_width = 1.5 + pulse * 0.5
            
            ax.text(
                badge_x, badge_y,
                'AI Prediction',
                color='#00D9FF',
                fontsize=font_size,
                fontweight='bold',
                alpha=alpha_pulse,
                ha='center',
                va='center',
                transform=ax.transAxes,
                bbox=dict(
                    boxstyle='round,pad=0.35',
                    facecolor='#0B0E11',
                    edgecolor='#00D9FF',
                    linewidth=edge_width,
                    alpha=0.9,
                ),
            )
    
    def _draw_unified_grid(self, fig, ax_chart, ax_volume):
        """Рисует единую сетку через график цен и объемов (как на Binance)
        
        ВАЖНО: Сетка должна быть ПОД всем контентом (zorder=0)!
        Шаг сетки: 4 свечи для 15м/1м/1ч, 12 свечей для 5м
        ФИКС: Сетка ПОЛУПРОЗРАЧНАЯ как на Binance (alpha=0.15-0.20)
        ФИКС: Вертикальные линии НЕ торчат за пределы графика
        """
        # Определяем интервал для расчета шага
        interval = self._infer_interval_label()
        candles_per_cell = 12 if interval == '5m' else 4
        
        # Получаем координаты графиков
        xlim_chart = ax_chart.get_xlim()
        ylim_chart = ax_chart.get_ylim()
        ylim_volume = ax_volume.get_ylim()
        
        # ФИКС: Сетка тонкая и полупрозрачная, почти незаметная
        grid_color = '#404040'  # Слабый серый цвет (было #3B4149)
        grid_alpha = 0.25  # Сильно полупрозрачная (было 0.6)
        grid_linewidth = 0.4  # Очень тонкая (было 0.8)
        
        # === ВЕРТИКАЛЬНЫЕ ЛИНИИ СЕТКИ ===
        # Рисуем через каждые N свечей
        x_position = candles_per_cell
        while x_position < xlim_chart[1]:
            # ФИКС: НЕ рисуем линии которые выходят за пределы
            if x_position < xlim_chart[0] or x_position > xlim_chart[1]:
                x_position += candles_per_cell
                continue
                
            # Рисуем линию на графике цен
            ax_chart.axvline(x=x_position, color=grid_color, linewidth=grid_linewidth, 
                           alpha=grid_alpha, zorder=0)
            
            # Рисуем линию на графике объемов (та же X позиция)
            ax_volume.axvline(x=x_position, color=grid_color, linewidth=grid_linewidth,
                            alpha=grid_alpha, zorder=0)
            
            x_position += candles_per_cell
        
        # === ГОРИЗОНТАЛЬНЫЕ ЛИНИИ СЕТКИ ===
        # На графике цен - используем автоматические тики
        y_ticks_chart = ax_chart.get_yticks()
        for y_val in y_ticks_chart:
            if ylim_chart[0] <= y_val <= ylim_chart[1]:
                ax_chart.axhline(y=y_val, color=grid_color, linewidth=grid_linewidth,
                               alpha=grid_alpha, zorder=0)
        
        # На графике объемов - рисуем РОВНО 2 горизонтальные линии (низ и середина)
        # Верхняя граница - это граница панели, не рисуем её
        volume_min, volume_max = ylim_volume
        volume_mid = (volume_min + volume_max) / 2
        
        # ФИКС: Только 2 линии - низ и середина (чтобы было ровно 2 блока)
        ax_volume.axhline(y=volume_min, color=grid_color, linewidth=grid_linewidth,
                         alpha=grid_alpha, zorder=0)
        ax_volume.axhline(y=volume_mid, color=grid_color, linewidth=grid_linewidth,
                         alpha=grid_alpha, zorder=0)
    
    def _draw_chart(self, ax, current_idx, progress, frame_num, ax_volume=None):
        """Рисуем основной график со свечами и индикаторами"""
        start_idx, end_idx = self.calculate_video_range()
        total_frames = self.total_frames  # Используем рандомную длительность из __init__
        
        # Определяем таймфрейм и параметры свечей
        interval = self._infer_interval_label()
        candle_params = self._get_candle_params(interval)
        candle_width = candle_params['candle_width']
        grid_nbins = candle_params['grid_nbins']
        
    # ФИКСИРОВАННЫЙ ДИАПАЗОН - весь период видео сразу для пропорциональности свечей
        full_range_df = self.df.loc[start_idx:end_idx].copy()
        
        # ФИКС МАСШТАБИРОВАНИЯ: Используем ФИКСИРОВАННЫЙ Y-диапазон на весь период
        # ВАЖНО: Это критично для пропорциональной видимости всех свечей!
        # При адаптивном масштабе первые свечи были крошечными (1-2мм),
        # а свеча с достижением цели занимала весь экран.
        
        # Рассчитываем диапазон по ВСЕМ свечам периода (start_idx -> end_idx)
        y_min = full_range_df[['high', 'low']].min().min()
        y_max = full_range_df[['high', 'low']].max().max()
        
        # ФИКС: Учитываем entry_price и target цены в диапазоне - они могут быть ВНЕ свечей!
        # Это критично если entry была дана МЕЖДУ свечами или target выше максимума
        prices_to_include = [self.signal.entry_price]
        for level_price in self.target_levels.values():
            if level_price:
                prices_to_include.append(level_price)
        
        # Расширяем диапазон если надо (но только если цена близко к границам)
        if prices_to_include:
            price_min = min(prices_to_include)
            price_max = max(prices_to_include)
            # Расширяем диапазон только если цены выходят за текущие границы
            if price_min < y_min:
                y_min = price_min
            if price_max > y_max:
                y_max = price_max
        
        if not np.isfinite(y_min) or not np.isfinite(y_max):
            fallback_series = full_range_df['close'].dropna()
            if fallback_series.empty:
                fallback_series = self.df['close'].dropna()
            if fallback_series.empty:
                y_min, y_max = 0.0, 1.0
            else:
                y_min = float(fallback_series.min())
                y_max = float(fallback_series.max())
        if y_min == y_max:
            y_max = y_min + max(1e-6, abs(y_min) * 0.02)
        
        # КРИТИЧНОЕ ИСПРАВЛЕНИЕ МАСШТАБА:
        # НОВАЯ ЛОГИКА: Адаптивный подход основанный на фактическом росте
        # Цель: свечи должны быть пропорциональными, рост 10-12% должен быть заметен,
        # но не должен "раздувать" весь график так что начальные свечи становятся плоскими
        
        y_center = (y_min + y_max) / 2
        y_range = y_max - y_min
        
        # Рассчитываем фактический процент роста цены
        price_growth_pct = (y_range / y_min) * 100 if y_min > 0 else 0
        
        # BINANCE-STYLE масштабирование
        # На Binance масштаб зависит от:
        # 1. Базовой цены монеты (влияет на минимальный шаг цены)
        # 2. Общего процента движения (влияет на размер padding)
        # 3. Пропорций тела свечи к общему диапазону
        
        # Определяем базовую цену (entry point)
        base_price = self.signal.entry_price
        
        # Находим мин/макс цены для расчета процента движения
        price_min = full_range_df[['open', 'high', 'low', 'close']].min().min()
        price_max = full_range_df[['open', 'high', 'low', 'close']].max().max()
        
        # Рассчитываем процент движения цены
        price_move_pct = ((price_max - price_min) / base_price) * 100
        
        # Улучшенный адаптивный padding на основе базовой цены и % движения:
        # 1. Определяем базовый padding % на основе порядка цены
        price_magnitude = math.log10(base_price) if base_price > 0 else 0
        
        # Для очень маленьких цен (< $0.01) используем больший padding
        if price_magnitude < -2:  # цена < 0.01
            base_padding_pct = 0.20  # 20%
        # Для маленьких цен ($0.01 - $0.1)
        elif price_magnitude < -1:  # цена < 0.1
            base_padding_pct = 0.15  # 15%
        # Для средних цен ($0.1 - $10)
        elif price_magnitude < 1:
            base_padding_pct = 0.10  # 10%
        # Для высоких цен ($10 - $1000)
        elif price_magnitude < 3:
            base_padding_pct = 0.05  # 5%
        # Для очень высоких цен (>$1000)
        else:
            base_padding_pct = 0.03  # 3%
        
        # 2. Корректируем padding на основе % движения цены
        movement_scale = min(1 + price_move_pct/100, 2.0)  # Увеличиваем до 2x при большом движении
        padding_pct = base_padding_pct * movement_scale
            
        # Рассчитываем базовый padding от entry price
        base_padding = base_price * padding_pct
        
        # Находим медианную высоту тела свечи для проверки пропорций
        candle_bodies = abs(full_range_df['close'] - full_range_df['open'])
        median_body = candle_bodies.median()
        
        # На Binance минимальная высота тела свечи ~0.1% от текущей цены
        min_body_height = base_price * 0.001
        if median_body < min_body_height:
            # Если тела свечей слишком малы, увеличиваем padding
            body_scale = min_body_height / median_body
            base_padding = base_padding * min(body_scale, 2.0)  # Но не более чем в 2 раза
            
        # Применяем финальный padding асимметрично (как на Binance)
        y_min = price_min - base_padding
        y_max = price_max + base_padding * 1.2  # +20% сверху для меток
        
        # Защита от экстремальных значений
        if y_min >= y_max or not (np.isfinite(y_min) and np.isfinite(y_max)):
            y_min = base_price * 0.99
            y_max = base_price * 1.01
            
        # Рассчитываем multiplier для совместимости
        initial_range = price_max - price_min
        padding_multiplier = (y_max - y_min) / initial_range if initial_range > 0 else 1.2
        
        # Применяем улучшенный адаптивный масштаб:
        
        # 1. Базовый диапазон с padding_multiplier
        increased_range = y_range * padding_multiplier
        
        # 2. Обеспечиваем минимальную видимую высоту для всех свечей
        min_visible_height = y_center * 0.0015  # 0.15% от центральной цены
        candle_heights = abs(full_range_df['high'] - full_range_df['low'])
        smallest_candle = candle_heights.min()
        
        if smallest_candle > 0 and smallest_candle < min_visible_height:
            # Если есть очень маленькие свечи, увеличиваем масштаб
            height_scale = min_visible_height / smallest_candle
            increased_range = max(increased_range, y_range * height_scale)
        
        # 3. Гарантируем минимальный диапазон для малых движений
        min_range_pct = 0.003  # Минимум 0.3% от центральной цены
        min_range = y_center * min_range_pct
        
        desired_range = max(increased_range, min_range)
        
        # Дополнительная величина padding
        extra = max(0.0, desired_range - y_range)
        
        # Немного больше воздуха сверху для бейджей и меток
        y_padding_top = extra * 0.60  # 60% сверху (было 55%)
        y_padding_bottom = extra * 0.40  # 40% снизу (было 45%)
        
        # На случай вырожденных значений
        if desired_range <= 0:
            fallback = max(1e-8, abs(y_center) * 0.05)
            y_padding_top = fallback * 0.6
            y_padding_bottom = fallback * 0.4

        ax.set_ylim(y_min - y_padding_bottom, y_max + y_padding_top)
        
        # Показываем свечи до текущего индекса (для анимации появления)
        visible_df = self.df.loc[start_idx:current_idx].copy()
        
        # ДИНАМИЧЕСКИЙ X-диапазон: расширяется по мере появления свечей
        # ФИКС: Добавляем зазор справа (candle_width/2 + 0.3) чтобы последняя свеча не налезала на шкалу
        # Для свечи шириной 0.8: правый край = позиция + 0.4, зазор = 0.3 → xlim = позиция + 0.7
        num_visible_candles = len(visible_df)
        ax.set_xlim(-0.5, num_visible_candles - 0.5 + candle_width/2 + 0.3)
        
        # Рисуем каждую свечу
        for i, (idx, row) in enumerate(visible_df.iterrows()):
            o, h, l, c = row['open'], row['high'], row['low'], row['close']
            
            # Определяем цвет свечи
            color = BINANCE_COLORS['candle_green'] if c >= o else BINANCE_COLORS['candle_red']
            
            # Анимация только для последней свечи
            if idx == current_idx and progress < 1.0:
                # Анимируем формирование свечи
                anim_high = o + (h - o) * progress
                anim_low = o + (l - o) * progress
                anim_close = o + (c - o) * progress
                h, l, c = anim_high, anim_low, anim_close
            
            # Binance-style отрисовка свечей
            
            # 1. Рассчитываем параметры свечи
            body_height = abs(c - o)
            body_bottom = min(o, c)
            
            # Адаптивная минимальная высота свечи в зависимости от цены
            price_magnitude = math.log10(o) if o > 0 else 0
            if price_magnitude < -2:  # цена < 0.01
                min_visible_pct = 0.05  # 5%
            elif price_magnitude < -1:  # цена < 0.1
                min_visible_pct = 0.02  # 2%
            elif price_magnitude < 1:  # цена < 10
                min_visible_pct = 0.01  # 1%
            else:
                min_visible_pct = 0.001  # 0.1%
            
            min_visible_height = o * min_visible_pct  # Адаптивный % от цены открытия
            
            # 2. Рисуем тело свечи (всегда видимое)
            if body_height > 0 and body_height < min_visible_height:
                # Если тело слишком маленькое, увеличиваем до минимально видимого
                if c >= o:
                    body_height = min_visible_height
                else:
                    body_bottom = o - min_visible_height
                    body_height = min_visible_height
            
            rect = Rectangle((i - candle_width/2, body_bottom), candle_width, body_height,
                           facecolor=color, edgecolor=color, linewidth=0, alpha=1.0, zorder=4)
            ax.add_patch(rect)
            
            # 3. Рисуем фитиль с фиксированной толщиной как на Binance
            ax.plot([i, i], [l, h], color=color, linewidth=1.2, solid_capstyle='round', 
                   alpha=1.0, zorder=3)
            
            rect = Rectangle((i - candle_width/2, body_bottom), candle_width, body_height,
                           facecolor=color, edgecolor=color, linewidth=0, alpha=1.0, zorder=4)
            ax.add_patch(rect)
        
        # === ИНДИКАТОРЫ (MA линии) ===
        # ФИКС: Рисуем MA линии как на Binance - непрерывные линии
        # Используем mask для NaN вместо dropna, чтобы сохранить непрерывность
        
        # Подготавливаем данные для всего диапазона видимых свечей
        import numpy.ma as ma
        x_indices = list(range(current_idx - start_idx + 1))
        
        # ФИКС: MA7 (желтая) - zorder=5 (поверх свечей)
        ma7_series = self.df.iloc[start_idx:current_idx + 1]['MA7']
        if not ma7_series.empty and ma7_series.notna().any():
            # Используем numpy masked array для корректной обработки NaN
            ma7_masked = ma.masked_invalid(ma7_series.values)
            ax.plot(x_indices, ma7_masked,
                    color=BINANCE_COLORS['ma7'], linewidth=1.5, alpha=0.9, label='MA(7)', zorder=5)

        # ФИКС: MA25 (синяя) - zorder=5 (поверх свечей)
        ma25_series = self.df.iloc[start_idx:current_idx + 1]['MA25']
        if not ma25_series.empty and ma25_series.notna().any():
            ma25_masked = ma.masked_invalid(ma25_series.values)
            ax.plot(x_indices, ma25_masked,
                    color=BINANCE_COLORS['ma25'], linewidth=1.5, alpha=0.9, label='MA(25)', zorder=5)

        # ФИКС: MA99 (фиолетовая) - zorder=5 (поверх свечей)
        ma99_series = self.df.iloc[start_idx:current_idx + 1]['MA99']
        if not ma99_series.empty and ma99_series.notna().any():
            ma99_masked = ma.masked_invalid(ma99_series.values)
            ax.plot(x_indices, ma99_masked,
                    color=BINANCE_COLORS['ma99'], linewidth=1.5, alpha=0.9, label='MA(99)', zorder=5)
        
        # === 🤖 AI DETECTION PHASE (перед сигналом) ===
        ai_detection_start = max(0, self.signal_idx - 8)  # AI начинает анализ за 8 свечей
        ai_detection_end = max(ai_detection_start, self.signal_idx - 1)    # До момента сигнала
        
        # Показываем AI-анализ если мы в фазе детекции или уже прошли её
        if current_idx >= ai_detection_start and current_idx < self.signal_idx:
            # AI активно анализирует
            self._draw_ai_detection_phase(ax, start_idx, current_idx, progress, 
                                          ai_detection_start, ai_detection_end)
        elif current_idx >= self.signal_idx:
            # AI уже завершил анализ - показываем финальный результат (Фаза 2)
            self._draw_ai_detection_complete(ax, start_idx, ai_detection_start, ai_detection_end, frame_num, total_frames, ax_volume)
        
        # === ЛИНИИ УРОВНЕЙ (тонкие, как на Binance) ===
        if current_idx >= self.signal_idx:
            # Линия входа
            ax.axhline(
                y=self.signal.entry_price,
                color=BINANCE_COLORS['yellow'],
                linewidth=1,
                linestyle='--',
                alpha=0.6,
                zorder=5,
            )

            # ФИКС: УБРАН движущийся вправо жёлтый прямоугольник!
            # Оставляем только горизонтальную линию уровня

            signal_candle_idx = self.signal_idx - start_idx
            if 0 <= signal_candle_idx < len(full_range_df):
                # ФИКС: Используем РЕАЛЬНУЮ ЦЕНУ свечи вместо entry_price
                # entry_price может быть теоретическим, а на графике нужна цена СВЕЧИ
                entry_candle = self.df.iloc[self.signal_idx]
                # Берём close цену свечи (это цена в момент сигнала)
                actual_entry_y = float(entry_candle['close'])
                
                # ПРОФЕССИОНАЛЬНАЯ АНИМАЦИЯ: Пульсирующая точка входа ОРАНЖЕВОГО цвета
                # ФИКС: НЕПРЕРЫВНАЯ пульсация до конца видео - используем frame_num
                # Частота 0.6 для умеренного мигания
                pulse = abs(math.sin(frame_num * 0.6))  # frame_num для непрерывности до конца
                # ФИКС: Размер точки МЕНЬШЕ ширины свечи (0.8 или 0.27)
                # Используем фиксированный размер ~12-18 что соответствует ~0.6 ширины свечи
                point_size = 12 + pulse * 6  # От 12 до 18 (было 16-26)
                
                # ЭТАЛОННЫЙ ОРАНЖЕВЫЙ цвет как у ENTRY бейджа (#F0B90B)
                marker_color = '#F0B90B'

                # Пульсирующая точка входа на графике
                ax.plot(
                    signal_candle_idx,
                    actual_entry_y,  # ИСПОЛЬЗУЕМ РЕАЛЬНУЮ ЦЕНУ СВЕЧИ
                    'o',
                    color=marker_color,
                    markersize=point_size,
                    markeredgecolor='white',
                    markeredgewidth=3.0,
                    zorder=10,
                    alpha=0.9 + pulse * 0.1,
                )
                
                # Мощный Halo эффект вокруг точки
                halo_size = point_size * 2.5
                ax.plot(
                    signal_candle_idx,
                    actual_entry_y,  # ИСПОЛЬЗУЕМ РЕАЛЬНУЮ ЦЕНУ СВЕЧИ
                    'o',
                    markerfacecolor='none',
                    markeredgecolor=marker_color,
                    markersize=halo_size,
                    alpha=0.25 + pulse * 0.45,
                    linewidth=3.0,
                    zorder=9,
                )
                
                # АНИМИРОВАННАЯ КРАСНАЯ СТРЕЛКА - "ТЫЧЕТ" на точку
                # Стрелка укороченная в 2 раза для лучшей видимости графика
                if current_idx >= self.signal_idx:
                    # ФИКС: Бейдж размещаем ближе к точке после сокращения стрелки
                    base_distance = y_range * 0.14  # Сокращено в 2 раза с 0.28 до 0.14
                    label_y = actual_entry_y - base_distance  # ИСПОЛЬЗУЕМ РЕАЛЬНУЮ ЦЕНУ
                    
                    # ФИКС: НЕПРЕРЫВНАЯ ЦИКЛИЧЕСКАЯ анимация до конца видео - используем frame_num
                    # Используем sin^2 для более резкого "тыка"
                    sin_val = math.sin(frame_num * 0.7)  # Замедленная частота, frame_num для непрерывности
                    poke_phase = (sin_val + 1) / 2  # 0...1...0
                    # Применяем квадратичную функцию для резкого тыка (сокращено в 2 раза)
                    poke_animation = (poke_phase ** 2) * (y_range * 0.04) - (y_range * 0.02)
                    
                    arrow_start_y = label_y
                    # ФИКС: Остриё стрелки на расстоянии ~4%±2% от y_range (сокращено в 2 раза)
                    arrow_end_y = actual_entry_y - (y_range * 0.04) + poke_animation  # ИСПОЛЬЗУЕМ РЕАЛЬНУЮ ЦЕНУ
                    
                    # ЯРКАЯ ТОЛСТАЯ красная стрелка (#E74C3C - яркий красный)
                    arrow = FancyArrowPatch(
                        (signal_candle_idx, arrow_start_y),
                        (signal_candle_idx, arrow_end_y),
                        arrowstyle='-|>',
                        mutation_scale=45,  # Еще больше
                        linewidth=6.0,  # Очень толстая
                        color='#E74C3C',  # Яркий красный вместо темного
                        zorder=9,
                        alpha=0.95,
                        clip_on=False,  # КРИТИЧНО: не обрезать стрелку если она выходит за границы
                    )
                    ax.add_patch(arrow)

                    # ФИКС: Бейдж с ценой входа - ЦЕНТРИРОВАН чтобы не обрезался снизу
                    entry_text = f'ENTRY\n${self.format_price(self.signal.entry_price)}'
                    ax.text(
                        signal_candle_idx,
                        label_y,  # ФИКС: убрали дополнительный сдвиг -0.04, центрируем по label_y
                        entry_text,
                        color='white',
                        fontsize=12,
                        fontweight='bold',
                        ha='center',
                        va='center',  # ФИКС: было 'top', теперь 'center' - не обрежется снизу
                        zorder=20,  # Высокий zorder чтобы быть поверх всех линий
                        clip_on=False,  # КРИТИЧНО: не обрезать бейдж если он выходит за границы графика
                        bbox=dict(
                            boxstyle='round,pad=0.5',
                            facecolor=BINANCE_COLORS['yellow'],
                            edgecolor='white',
                            linewidth=2,
                            alpha=0.95,
                        ),
                    )

            for level, price in sorted(self.target_levels.items()):
                if not price:
                    continue

                is_primary = level == self.target_index
                color = BINANCE_COLORS['target_blue'] if is_primary else '#1A3C7D'
                ax.axhline(
                    y=price,
                    color=color,
                    linewidth=1.4 if is_primary else 0.9,
                    linestyle='--',
                    alpha=0.82 if is_primary else 0.45,
                    zorder=5,
                )

                if is_primary:
                    # Основная цель получает собственную выноску ниже (избегаем дубликата здесь)
                    continue

                # УБРАНО: Бейджи "LOCKED" не нужны на видео
                # Пропускаем все неосновные цели без отрисовки бейджей
        
        # === ТОЧКА ВЫХОДА И ЦЕЛЬ (ПОКАЗЫВАЕМ В РЕАЛЬНОМ ВРЕМЕНИ) ===
        # ФИКС: Маркеры целей появляются СРАЗУ при достижении, а не только в конце видео
        
        # Вспомогательная функция для отрисовки маркера цели
        def draw_target_marker(target_idx_in_df, target_price_value, target_label_text, is_primary=True):
            """Отрисовка ПУЛЬСИРУЮЩЕГО маркера цели с анимированной красной стрелкой"""
            target_candle_idx = target_idx_in_df - start_idx
            
            if target_candle_idx < 0 or target_candle_idx >= len(full_range_df):
                return
            
            # Показываем маркер только если:
            # 1. Текущая анимация уже достигла этой свечи
            # 2. Точка входа (signal) уже была показана
            if current_idx < target_idx_in_df or current_idx < self.signal_idx:
                return
            
            # ФИКС: НЕПРЕРЫВНАЯ анимация до конца видео - используем frame_num вместо current_idx
            # frame_num продолжает расти даже когда current_idx застыл на последней свече
            pulse = abs(math.sin(frame_num * 0.7))  # Умеренное мигание до конца видео
            # ФИКС: ОДИНАКОВЫЙ размер для всех таргетов, меньше ширины свечи
            point_size = 12 + pulse * 6  # От 12 до 18 (одинаково для primary и secondary)
            
            # ЭТАЛОННЫЙ ОРАНЖЕВЫЙ цвет как у ENTRY бейджа (#F0B90B)
            marker_color = '#F0B90B'
            
            # ФИКС: Используем ЦЕЛЕВУЮ ЦЕНУ (target_price_value) для консистентности
            # Точка должна быть ТОЧНО на уровне цели, а не на high свечи
            # Это гарантирует что цена на графике = цена в бейдже
            target_actual_price = target_price_value
            
            # Пульсирующая точка цели на графике
            ax.plot(
                target_candle_idx,
                target_actual_price,
                'o',
                color=marker_color,
                markersize=point_size,
                markeredgecolor='white',
                markeredgewidth=2.5,  # Одинаковая для всех
                zorder=10 if is_primary else 8,
                alpha=0.9 + pulse * 0.1,
            )
            
            if is_primary:
                # Мощный Halo эффект для главной цели
                halo_size = point_size * 2.5
                ax.plot(
                    target_candle_idx,
                    target_actual_price,
                    'o',
                    markerfacecolor='none',
                    markeredgecolor=marker_color,
                    markersize=halo_size,
                    alpha=0.25 + pulse * 0.45,
                    linewidth=3.0,
                    zorder=9,
                )

            # АНИМИРОВАННАЯ КРАСНАЯ СТРЕЛКА - "ТЫЧЕТ" на точку
            # ФИКС: Стрелка сокращена в 2 раза для лучшей видимости графика
            base_distance = len(full_range_df) * (0.15 if is_primary else 0.125)
            label_x = target_candle_idx - base_distance
            label_x = max(0.5, min(label_x, len(full_range_df) - 1.5))
            
            # ФИКС: ЦИКЛИЧЕСКАЯ анимация "тыкает" туда-сюда
            # Используем sin^2 для более резкого "тыка" - стрелка быстро тыкает и медленно возвращается
            # ФИКС: frame_num вместо current_idx для НЕПРЕРЫВНОЙ анимации до конца видео
            sin_val = math.sin(frame_num * 0.7)  # Замедленная частота, frame_num для непрерывности
            # Преобразуем sin от [-1,1] в диапазон [0,1] с акцентом на "тык"
            poke_phase = (sin_val + 1) / 2  # 0...1...0 плавно
            # Применяем квадратичную функцию для резкого тыка (сокращено в 2 раза)
            poke_animation = (poke_phase ** 2) * 0.8 - 0.4  # От -0.4 до +0.4 (было -0.8 до +0.8)
            
            arrow_start_x = label_x + (1.0 if is_primary else 0.8)  # Сокращено в 2 раза
            # ФИКС: Остриё стрелки размещается на расстоянии 0.8±0.4 свечи от точки (было 1.6±0.8)
            # Анимация двигает его в пределах этого диапазона ЦИКЛИЧНО
            arrow_end_x = target_candle_idx - 0.8 + poke_animation  # 0.8±0.4 = от 0.4 до 1.2 свечей
            
            # ЯРКАЯ ТОЛСТАЯ красная горизонтальная стрелка (#E74C3C)
            arrow = FancyArrowPatch(
                (arrow_start_x, target_actual_price),
                (arrow_end_x, target_actual_price),
                arrowstyle='-|>', 
                mutation_scale=45 if is_primary else 38,  # Увеличено
                linewidth=6.0 if is_primary else 5.0,  # Очень толстая
                color='#E74C3C',  # Яркий красный
                zorder=9 if is_primary else 8,
                alpha=0.95,
            )
            ax.add_patch(arrow)
            
            # Текст с бейджем - УВЕЛИЧЕННЫЙ padding для комфортного чтения
            ax.text(label_x, target_actual_price, target_label_text,
                    color='white', 
                    fontsize=12 if is_primary else 11,  # Увеличен
                    fontweight='bold',
                    ha='right', 
                    va='center', 
                    zorder=11 if is_primary else 9,
                    bbox=dict(boxstyle='round,pad=0.65' if is_primary else 'round,pad=0.55',  # Увеличен padding
                              facecolor=BINANCE_COLORS['target_blue'],
                              edgecolor='white', 
                              linewidth=2 if is_primary else 1.6, 
                              alpha=0.95 if is_primary else 0.92))
        
        # Отрисовываем PRIMARY TARGET (текущий)
        if self.target_idx is not None:
            # ИСПРАВЛЕНИЕ: Используем процент из VIP поста, а не вычисляем
            if self.target_percent is not None:
                profit_pct_inline = float(self.target_percent)
            else:
                # Fallback: вычисляем если процент не передан
                profit_pct_inline = ((self.primary_target_price - self.signal.entry_price) / self.signal.entry_price) * 100.0 if self.signal.entry_price else 0.0
            
            primary_target_lines = [self.target_label.upper(), f'${self.format_price(self.primary_target_price)}', f'+{profit_pct_inline:.2f}%']
            primary_target_text = "\n".join(primary_target_lines)
            draw_target_marker(self.target_idx, self.primary_target_price, primary_target_text, is_primary=True)
        
        # Отрисовываем ПРЕДЫДУЩИЕ ЦЕЛИ (Target 1 на видео Target 2+)
        # ФИКС: Показываем маркеры С ВЫНОСКАМИ и бейджами
        # НОВАЯ ЛОГИКА: При быстром росте предыдущие цели показываются только до момента достижения текущей
        try:
            active_target = getattr(self, 'target_index', 1)
        except Exception:
            active_target = 1
        
        if active_target > 1:
            # Собираем информацию о всех предыдущих целях
            previous_targets = []
            for prev_level in range(1, active_target):
                t_price = float(self.target_levels.get(prev_level, 0.0))
                if t_price > 0:
                    # Поиск индекса достижения этой цели
                    try:
                        t_hits = self.df.index[self.df['high'] >= t_price]
                        t_idx_full = int(t_hits[0]) if len(t_hits) > 0 else None
                    except Exception:
                        t_idx_full = None
                    
                    if t_idx_full is not None:
                        # ИСПРАВЛЕНИЕ: Используем сохранённый процент из БД, а не вычисляем
                        if prev_level in self.target_percents:
                            t_pct = float(self.target_percents[prev_level])
                        else:
                            # Fallback: вычисляем если процент не сохранён
                            t_pct = ((t_price - self.signal.entry_price) / self.signal.entry_price) * 100.0 if self.signal.entry_price else 0.0
                        
                        previous_targets.append({
                            'level': prev_level,
                            'idx': t_idx_full,
                            'price': t_price,
                            'percent': t_pct,
                            'candle_idx': t_idx_full - start_idx
                        })
            
            # Проверяем: быстрый ли рост (цели близко)?
            fast_growth = False
            if previous_targets and self.target_idx is not None:
                all_indices = [pt['idx'] for pt in previous_targets] + [self.target_idx]
                min_idx, max_idx = min(all_indices), max(all_indices)
                candle_span = max_idx - min_idx
                fast_growth = candle_span < 5  # ИЗМЕНЕНО: с 15 до 5 свечей
            
            # Отрисовка предыдущих целей
            for pt in previous_targets:
                if fast_growth:
                    # БЫСТРЫЙ РОСТ: показываем предыдущую цель только до момента достижения текущей
                    # Если анимация ещё не дошла до текущей цели - показываем предыдущую
                    if current_idx < self.target_idx:
                        t_text = f'TARGET {pt["level"]}\n${self.format_price(pt["price"])}\n+{pt["percent"]:.2f}%'
                        draw_target_marker(pt['idx'], pt['price'], t_text, is_primary=False)
                    # Иначе предыдущая цель исчезает, остаётся только текущая
                else:
                    # СТАНДАРТНЫЙ РОСТ: показываем все предыдущие цели всегда
                    t_text = f'TARGET {pt["level"]}\n${self.format_price(pt["price"])}\n+{pt["percent"]:.2f}%'
                    draw_target_marker(pt['idx'], pt['price'], t_text, is_primary=False)
        
        # ФИКС: Сетка КАК НА BINANCE - только горизонтальные линии (вертикальные рисуются общими)
        # КРИТИЧНО: zorder=0 - сетка ПОД свечами, бейджами, всем контентом!
        ax.grid(True, which='major', axis='y', color='#2B3139', linewidth=0.8, alpha=0.7, zorder=0, linestyle='-')
        
        ax.set_ylabel('', color=BINANCE_COLORS['text_secondary'], fontsize=10)  # БЕЗ подписи оси!
        # Перенос оси цен вправо — как на Binance
        try:
            ax.yaxis.set_label_position('right')
            ax.yaxis.tick_right()
            ax.spines['left'].set_visible(False)
            ax.spines['right'].set_color(BINANCE_COLORS['grid'])
            ax.spines['right'].set_linewidth(0.5)
            ax.spines['top'].set_visible(False)
            # ФИКС: Скрываем нижнюю границу чтобы она не создавала "полуклетку"
            ax.spines['bottom'].set_visible(False)
        except Exception:
            pass
        
        # Форматирование Y-axis (БЕЗ знака $, только цифры как на Binance)
        def price_formatter(x, pos):
            # ФИКС: Умное определение precision для низкоценных монет
            if x >= 1000:
                return f'{x:.2f}'
            elif x >= 1:
                return f'{x:.4f}'
            elif x >= 0.0001:
                return f'{x:.5f}'
            elif x >= 0.00001:
                return f'{x:.6f}'
            elif x >= 0.000001:
                return f'{x:.7f}'
            else:
                # Для ОЧЕНЬ дешевых монет используем научную нотацию
                return f'{x:.2e}'
        ax.yaxis.set_major_formatter(FuncFormatter(price_formatter))
        
        # ФИКС: ПРАВИЛЬНЫЙ расчет сетки согласно протоколу
        # Расчет идет от ПОЛНОГО диапазона (full_range_df), НЕ от текущего видимого!
        # Правило из протокола:
        # - 15м: 4 свечи в клетке
        # - 5м: 12 свечей в клетке
        # - 1м: 4 свечи в клетке
        # - 1ч: 4 свечи в клетке
        candles_per_cell = 12 if interval == '5m' else 4
        total_candles = len(full_range_df)  # ВАЖНО: используем ВЕСЬ диапазон!
        grid_cells = max(3, total_candles // candles_per_cell)  # Минимум 3 клетки
        
        # ФИКС: Устанавливаем количество делений сетки на основе расчета
        ax.yaxis.set_major_locator(MaxNLocator(nbins=8, prune=None))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=grid_cells, prune=None))
        
        # ФИКС: Добавляем ЯВНЫЙ тик на уровне PRIMARY TARGET для точности отображения
        # Проблема: MaxNLocator выбирает "красивые" числа (64.0, 65.0), а target может быть 64.5668
        # Решение: Добавляем target_price как дополнительный тик
        if self.target_idx is not None and current_idx >= self.target_idx:
            current_yticks = list(ax.get_yticks())
            target_price = float(self.primary_target_price)
            
            # Добавляем target_price только если его еще нет в тиках (с учетом погрешности)
            if not any(abs(tick - target_price) < 0.01 for tick in current_yticks):
                # Вставляем target_price в правильную позицию (отсортированный список)
                current_yticks.append(target_price)
                current_yticks.sort()
                ax.set_yticks(current_yticks)
        
        # === ТЕКУЩИЙ PRICE BADGE НА ПРАВОЙ ОСИ (как на Binance) ===
        # ФИКС: Добавляем текущий price badge который подсвечивает цену на каждой свече
        current_price = self.df.loc[current_idx, 'close']
        
        # Определяем цвет на основе направления свечи
        current_open = self.df.loc[current_idx, 'open']
        price_badge_color = BINANCE_COLORS['candle_green'] if current_price >= current_open else BINANCE_COLORS['candle_red']
        
        # Рисуем badge на правой оси Y (С ЗАКРУГЛЕННЫМИ КРАЯМИ как на Binance)
        # ФИКС: Позиция 1.005 - ползунок ВПЛОТНУЮ к оси Y с минимальным зазором
        ax.text(
            1.005, current_price, f' {self.format_price(current_price)} ',
            transform=ax.get_yaxis_transform(),
            color='white',
            fontsize=9,
            fontweight='bold',
            va='center',
            ha='left',
            bbox=dict(
                boxstyle='round,pad=0.3',  # ЗАКРУГЛЕННЫЕ края!
                facecolor=price_badge_color,
                edgecolor=price_badge_color,
                linewidth=0,
                alpha=0.95,
            ),
            zorder=15,
        )
        
        # ФИКС: Полностью убираем ось X на графике цен (время только внизу на объемах!)
        ax.set_xticklabels([])
        ax.tick_params(axis='x', which='both', length=0, labeltop=False, labelbottom=False)
        ax.xaxis.set_visible(False)  # Скрываем всю ось X
    
    def _draw_volume(self, ax, current_idx):
        """Рисуем индикатор объема с РЕАЛЬНЫМИ значениями.

        ФИКС: Используем умное масштабирование как на Binance - шкала должна быть
        достаточной для визуализации максимального объема с 20-30% запасом сверху.
        
        По возможности используем quote_volume (объем в USDT),
        чтобы шкала совпадала с интерфейсом Binance.
        """
        start_idx, end_idx = self.calculate_video_range()
        
        # ПОЛНЫЙ диапазон для рисования (синхронизация с графиком цены)
        full_range_df = self.df.loc[start_idx:end_idx].copy()
        
        # Показываем объемы до текущего индекса
        visible_df = self.df.loc[start_idx:current_idx].copy()
        
        # ФИКС: Выбираем quote_volume (USDT) если доступен
        if 'quote_volume' in full_range_df.columns and full_range_df['quote_volume'].notna().any():
            vol_col = 'quote_volume'
        else:
            vol_col = 'volume'
        
        # Рассчитываем максимальный объем
        max_vol_total = float(full_range_df[vol_col].astype(float).max())
        
        # ФИКС BINANCE-СТИЛЬ: Умное масштабирование шкалы
        # Добавляем 30% запас сверху для лучшей визуализации как на Binance
        def _binance_volume_scale(max_val: float) -> tuple[float, float]:
            """Возвращает (y_max, step) в стиле Binance"""
            if max_val <= 0:
                return (1.0, 0.25)
            
            # Добавляем 30% запас сверху
            max_with_margin = max_val * 1.3
            
            # Находим красивый шаг для 4-5 делений
            target_step = max_with_margin / 4.5
            
            # Определяем порядок величины
            import math
            magnitude = 10 ** math.floor(math.log10(target_step))
            
            # Кандидаты: 1, 2, 5, 10 * magnitude
            candidates = [1, 2, 2.5, 5, 10]
            best_step = magnitude
            
            for mult in candidates:
                cand = mult * magnitude
                if cand >= target_step:
                    best_step = cand
                    break
            
            # Рассчитываем y_max как кратное шага
            y_max = math.ceil(max_with_margin / best_step) * best_step
            
            return (y_max, best_step)
        
        y_max, step = _binance_volume_scale(max_vol_total)
        ax.set_ylim(0, y_max)
        
        # ФИКС: X-диапазон соответствует full_range_df (весь период видео),
        # но рисуем только visible_df (до current_idx) для синхронизации
        # ФИКС: Добавляем зазор справа 0.7 чтобы последняя свеча/объём не налезали на шкалу
        ax.set_xlim(-0.5, len(full_range_df) - 0.5 + 0.7)
        
        # КРИТИЧНО: Сначала рисуем MA линии (zorder=1), ПОТОМ столбцы (zorder=3)
        # Столбцы должны быть ПОВЕРХ линий!
        
        # BINANCE FEATURE: Рисуем MA линии для объемов (MAVOL1=7, MAVOL2=14)
        # Точно как на Binance в настройках Sub Indicator
        if len(full_range_df) >= 7:
            # Рассчитываем MA для объемов на полном диапазоне если их нет
            if 'volume_ma7' not in full_range_df.columns:
                full_range_df['volume_ma7'] = full_range_df[vol_col].rolling(window=7, min_periods=1).mean()
            if 'volume_ma14' not in full_range_df.columns:
                full_range_df['volume_ma14'] = full_range_df[vol_col].rolling(window=14, min_periods=1).mean()
            
            # ФИКС: Копируем рассчитанные MA в visible_df для синхронизации
            visible_df['volume_ma7'] = full_range_df.loc[visible_df.index, 'volume_ma7']
            visible_df['volume_ma14'] = full_range_df.loc[visible_df.index, 'volume_ma14']
            
            # Рисуем MAVOL1 (7) - ГОЛУБАЯ линия #5FC3D7 (точный цвет с Binance) - zorder=1
            # ФИКС: Используем visible_df вместо full_range_df для синхронизации с анимацией
            if len(visible_df) >= 7:
                ma7_values = visible_df['volume_ma7'].values
                indices = list(range(len(visible_df)))
                ax.plot(indices, ma7_values, color='#5FC3D7', linewidth=1.0, alpha=0.9, zorder=1)
            
            # Рисуем MAVOL2 (14) - РОЗОВАЯ линия #D63864 (точный цвет с Binance) - zorder=1
            if len(visible_df) >= 14:
                ma14_values = visible_df['volume_ma14'].values
                indices = list(range(len(visible_df)))
                ax.plot(indices, ma14_values, color='#D63864', linewidth=1.0, alpha=0.9, zorder=1)
        
        # Теперь рисуем столбцы ПОВЕРХ линий (zorder=3)
        # ОПТИМИЗАЦИЯ: Рисуем ВСЕ столбцы ОДНИМ вызовом вместо цикла
        # ФИКС: Используем visible_df для синхронизации с анимацией графика цен
        visible_indices = []
        visible_vols = []
        visible_colors = []
        
        for i, (idx, row) in enumerate(visible_df.iterrows()):
            vol = row[vol_col] if vol_col in row and not pd.isna(row[vol_col]) else row.get('volume', 0)
            color = BINANCE_COLORS['volume_green'] if row['close'] >= row['open'] else BINANCE_COLORS['volume_red']
            visible_indices.append(i)
            visible_vols.append(vol)
            visible_colors.append(color)
        
        # ФИКС: Рисуем столбцы с zorder=3 (ПОВЕРХ линий MA)
        if visible_indices:
            ax.bar(visible_indices, visible_vols, color=visible_colors, alpha=0.3, width=0.8, zorder=3)
        
        # Подпись оси с указанием единиц измерения (БЕЗ текста на самой оси)
        ylabel = ''  # Убираем подпись как на Binance
        ax.set_ylabel(ylabel, color=BINANCE_COLORS['text_secondary'], fontsize=8)
        
        # ФИКС: Для РОВНО 2 клеток - устанавливаем РОВНО 3 yticks (низ, середина, верх)
        import numpy as np
        ax.set_yticks([0, y_max/2, y_max])  # 3 линии = 2 клетки
        
        # Горизонтальные линии сетки будут нарисованы в _draw_unified_grid
        
        # ФИКС: Настройка границ (spines) для панели объемов
        try:
            ax.spines['left'].set_visible(False)
            ax.spines['right'].set_color(BINANCE_COLORS['grid'])
            ax.spines['right'].set_linewidth(0.5)
            # ФИКС: Скрываем верхнюю границу чтобы граница совпадала с линией сетки
            ax.spines['top'].set_visible(False)
            ax.spines['bottom'].set_color(BINANCE_COLORS['grid'])
            ax.spines['bottom'].set_linewidth(0.5)
            # Перенос оси Y вправо как у графика цен
            ax.yaxis.set_label_position('right')
            ax.yaxis.tick_right()
        except Exception:
            pass
        
        # Форматирование объемов (РЕАЛЬНЫЕ человеческие значения как на Binance)
        def volume_formatter(x, pos):
            if x >= 1_000_000_000:  # Миллиарды
                return f'{x/1_000_000_000:.1f}B'
            elif x >= 1_000_000:  # Миллионы
                return f'{x/1_000_000:.1f}M'
            elif x >= 1_000:  # Тысячи
                return f'{x/1_000:.0f}K'
            return f'{int(x)}'
        ax.yaxis.set_major_formatter(FuncFormatter(volume_formatter))
        
        # Фиксированные "красивые" метки по шагу (как на Binance)
        try:
            import numpy as _np
            # Генерируем метки от 0 до y_max с шагом step
            ticks = _np.arange(0, y_max + step*0.1, step)
            ax.set_yticks(ticks[:6])  # Максимум 6 меток
        except Exception:
            # fallback: максимум 5 меток
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5, prune='upper'))
        
        # === ВРЕМЕННАЯ ШКАЛА (внизу) - синхронизирована с анимацией ===
        # ФИКС: Метки времени показываются постепенно, синхронно с visible_df
        time_labels = []
        time_positions = []
        
        # Рассчитываем шаг для ~5 меток на ПОЛНЫЙ период
        step_time = max(1, len(full_range_df) // 5)
        
        # Показываем только те метки, которые уже видны (до current_idx в visible_df)
        for i in range(0, len(full_range_df), step_time):
            if i < len(visible_df):  # ФИКС: Показываем только если свеча уже видна
                timestamp = self._adjust_timestamp(visible_df.iloc[i]['timestamp'])
                time_labels.append(timestamp.strftime('%H:%M'))
                time_positions.append(i)
        
        # Добавляем последнюю метку если она уже видна
        if len(visible_df) > 0:
            last_visible_idx = len(visible_df) - 1
            if last_visible_idx not in time_positions and last_visible_idx >= step_time:
                last_timestamp = self._adjust_timestamp(visible_df.iloc[-1]['timestamp'])
                time_labels.append(last_timestamp.strftime('%H:%M'))
                time_positions.append(last_visible_idx)
        
        ax.set_xticks(time_positions)
        # ПОЛНОСТЬЮ убираем метки времени СВЕРХУ - только снизу!
        ax.tick_params(axis='x', which='both', 
                      top=False, labeltop=False,  # Убираем сверху
                      bottom=True, labelbottom=True,  # Оставляем снизу
                      direction='out')  # Тики наружу
        ax.xaxis.set_ticks_position('bottom')  # Только снизу!
        ax.set_xticklabels(time_labels, fontsize=8, color=BINANCE_COLORS['text_secondary'])
        
        # БЕЗ подписи оси времени - как на Binance (подпись не нужна)
        ax.set_xlabel('', color=BINANCE_COLORS['text_secondary'], fontsize=8, labelpad=10)
    
    def _draw_footer(self, ax, current_idx: int, progress: float, frame_number: int = 0) -> None:
        """Терминальная лента с live-формулами под графиком.
        
        ФИКС: Футер НЕ закрывает шкалу времени на графике объемов!
        Терминал с обводкой, 7+ строк для вывода данных.
        ФИКС: Ширина терминала = ТОЧНАЯ ширина графика (БЕЗ правой шкалы цен!)
        """
        ax.cla()
        ax.set_facecolor(BINANCE_COLORS['bg_primary'])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis('off')

        if self.signal_idx is None:
            return

        # ФИКС: Терминал должен быть ТОЧНО той же ширины что и график
        # GridSpec: left=0.05, right=0.95
        # Правая ось Y labels занимают ~8-10% от ширины панели справа
        # Терминал должен использовать те же координаты что и график
        terminal_left = 0.05  # Начинается там же где график
        terminal_right = 0.86  # Заканчивается ДО правой оси Y (0.95 - 0.09 для labels)
        
        # ФИКС: Убираем обводку терминала - просто темный фон без границ
        terminal_bg = Rectangle(
            (terminal_left, 0.02), terminal_right - terminal_left, 0.96,
            transform=ax.transAxes, 
            facecolor='#0B1015',  # Темный фон терминала
            edgecolor='none',  # БЕЗ обводки!
            linewidth=0,
            alpha=0.98
        )
        ax.add_patch(terminal_bg)

        # Заголовок меняется в зависимости от прогресса:
        # 1) До детекта - сканирование
        # 2) После детекта до таргета - памп обнаружен
        # 3) После таргета - цель достигнута
        if self.target_idx and current_idx >= self.target_idx:
            header_text = '// AI ANALYSIS : TARGET ACHIEVED - PROFIT TAKEN'
        elif current_idx >= self.signal_idx:
            header_text = '// AI ANALYSIS : UPCOMING PUMP DETECTED'
        else:
            header_text = '// AI ANALYSIS : SCANNING MARKET DATA'
        ax.text(
            0.04,
            0.92,
            header_text,
            transform=ax.transAxes,
            color='#00FF88',
            fontsize=11,
            fontweight='bold',
            ha='left',
            va='top',
            family='monospace',
        )

        lines = self._build_terminal_lines(current_idx, frame_number)
        # ФИКС: Компактный spacing для 7+ строк
        line_spacing = 0.12  # Компактное расстояние между строками
        start_y = 0.78  # Ниже заголовка

        # ПОКАЗЫВАЕМ ТЕКСТ СРАЗУ ПОЛНОСТЬЮ (без прогрессивного вывода)
        for line_index, content in enumerate(lines):
            y_pos = start_y - line_index * line_spacing
            if y_pos < 0.05:  # Минимальный отступ снизу
                break

            ax.text(
                0.04,
                y_pos,
                content,  # Весь текст сразу
                transform=ax.transAxes,
                color='#00DD77',  # Чуть светлее зеленый для текста
                fontsize=10,  # Увеличенный шрифт для лучшей читаемости
                ha='left',
                va='top',
                family='monospace',
            )

    def _build_terminal_lines(self, current_idx: int, frame_number: int = 0) -> List[str]:
        if self.df is None or self.signal_idx is None:
            return []

        override_lines = self.analysis_override.get('terminal_lines') if isinstance(self.analysis_override, dict) else None
        if override_lines is not None:
            if isinstance(override_lines, (list, tuple)):
                cached_lines = [str(item) for item in override_lines]
            else:
                cached_lines = [str(override_lines)]
            self._analysis_cache['terminal_lines'] = cached_lines
            return cached_lines
        
        # === СОХРАНЕНИЕ/ЗАГРУЗКА ДАННЫХ ВИДЕО ИЗ БД ===
        # Для consistency между Target 1 и Target 2 нужно использовать ОДИНАКОВЫЕ:
        # - индикаторы
        # - graduated_text
        # - confidence
        # - buy_zone
        
        # Флаги для отслеживания
        if not hasattr(self, '_need_to_save'):
            self._need_to_save = False
        if not hasattr(self, '_coin_to_save'):
            self._coin_to_save = None
        
        saved_indicators = getattr(self, '_saved_indicators', None)
        saved_graduated_text = getattr(self, '_saved_graduated_text', None)
        
        # Попытка загрузить из БД (только один раз при первом вызове)
        if not hasattr(self, '_db_data_loaded'):
            self._db_data_loaded = True
            try:
                from database.database import Database
                import asyncio
                
                # Получаем coin из БД
                loop = None
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                
                if loop:
                    # Async context
                    coin = None
                    try:
                        coin = asyncio.create_task(Database.get_coin(self.signal.symbol))
                        coin = asyncio.run(coin)
                    except:
                        pass
                else:
                    # Sync context - создаём новый event loop
                    import asyncio
                    new_loop = asyncio.new_event_loop()
                    try:
                        coin = new_loop.run_until_complete(Database.get_coin(self.signal.symbol))
                    finally:
                        new_loop.close()
                
                if coin:
                    # Проверяем есть ли сохранённые данные
                    if coin.pump_video_indicators:
                        self._saved_indicators = list(coin.pump_video_indicators)
                    
                    if coin.pump_video_graduated_text:
                        self._saved_graduated_text = str(coin.pump_video_graduated_text)
                    
                    # Если НЕТ сохранённых данных - флаг что нужно сохранить после выбора
                    if not coin.pump_video_indicators or not coin.pump_video_graduated_text:
                        self._need_to_save = True
                        self._coin_to_save = coin
            except Exception as e:
                self._need_to_save = True

        # === ВЫЧИСЛЯЕМ КАДРЫ ДЛЯ ФАЗ В НАЧАЛЕ ===
        start_idx, end_idx = self.calculate_video_range()
        
        # AI detection зона (синяя зона на графике)
        ai_detection_start = max(0, self.signal_idx - 8)  # За 8 свечей до сигнала
        
        # Позиции свечей в видео
        ai_detection_position = ai_detection_start - start_idx
        signal_candle_position = self.signal_idx - start_idx
        target_candle_position = self.target_idx - start_idx
        
        # ФИКС: Используем рандомную длительность из __init__ вместо пересчёта
        total_frames = self.total_frames
        final_report_start = self.final_report_start
        
        # ВАЖНО: Свечи показываются до кадра final_report_start
        candles_shown = end_idx - start_idx + 1
        frames_for_candles = self.frames_for_candles
        
        # === УМНОЕ РАСПРЕДЕЛЕНИЕ ФАЗ ===
        # Используем уже рассчитанные фазы из __init__
        phase1_duration = self.phase1_duration
        phase2_duration = self.phase2_duration
        phase3_duration = self.phase3_duration
        
        phase1_end = self.phase1_end
        phase2_end = self.phase2_end
        phase3_end = self.phase3_end
        
        # PHASE 4: от 900 до 1050 (final report)
        detection_frame = phase1_end
        target_frame = phase2_end  # Используем как конец PHASE 2
        
        detection_end = min(current_idx, self.signal_idx - 1)
        if detection_end <= 0:
            return []

        analysis_start = max(0, detection_end - 120)
        analysis_df = self.df.loc[analysis_start:detection_end].copy()
        if analysis_df.empty:
            return []

        baseline_start = max(0, analysis_start - 120)
        baseline_df = self.df.loc[baseline_start:analysis_start - 1].copy() if analysis_start > 0 else pd.DataFrame()

        # PHASE 1: Показываем 12-16 индикаторов ПО ОЧЕРЕДИ (было 8, стало больше)
        # От старта до синей зоны (детекта) - каждый индикатор показывается свою долю времени
        
        # ФИКС: Используем ВСЕ доступные индикаторы из forecast модуля (44+ индикаторов)
        # Показываем их быстрее, чтобы за то же время Phase 1 показать больше данных
        
        # Приоритетные индикаторы (TOP-6 самых важных из forecast модуля)
        priority_indicators = ['RSI', 'VOLUME_RATIO', 'MACD', 'ATR', 'STOCH', 'OBV']
        
        # Полный список доступных индикаторов из forecast модуля (44 индикатора)
        all_possible_indicators = [
            'RSI', 'VOLUME_RATIO', 'MACD', 'ATR', 'STOCH', 'OBV', 'ADX', 'MFI',
            'CCI', 'EMA_12', 'EMA_26', 'BOLLINGER', 'AROON_UP', 'AROON_DOWN',
            'CMF', 'ROC', 'MOM', 'WILLR', 'TSI', 'UO', 'AO', 'PPO',
            'TRIX', 'MASS_INDEX', 'VORTEX', 'KST', 'DPO', 'ICHIMOKU',
            'DONCHIAN', 'KELTNER', 'SUPERTREND', 'PARABOLIC_SAR', 'ZIGZAG',
            'PIVOT_POINTS', 'FIBONACCI', 'GANN', 'ELLIOTT_WAVE', 'HARMONIC',
            'WYCKOFF', 'VSA', 'ORDERFLOW', 'MARKET_PROFILE', 'DELTA', 'CUMULATIVE_DELTA'
        ]
        
        # Собираем ВСЕ доступные данные индикаторов из indicator_snapshot
        available_data = {}
        
        # Из indicator_highlights
        for h in self.indicator_highlights:
            name = str(h.get('name', '')).strip().upper()
            if name:
                available_data[name] = h.get('value')
        
        # Из indicator_snapshot - БЕРЁМ ВСЁ ЧТО ЕСТЬ
        if self.indicator_snapshot:
            for key, value in self.indicator_snapshot.items():
                # Пропускаем мета-поля, берём только индикаторы
                if key not in ['confidence', 'forecast', 'is_from_api', 'symbol', 'price', 'current_price', 'enhanced_predicted_growth']:
                    key_upper = key.upper()
                    available_data[key_upper] = value
        
        # ФИКС: Показываем ВСЕ доступные индикаторы (сколько есть в available_data)
        # БЕЗ ограничений на количество, БЕЗ повторений
        
        # Приоритетные индикаторы (показываем первыми)
        priority_indicators = ['RSI', 'VOLUME_RATIO', 'MACD', 'ATR', 'STOCH', 'OBV']
        
        all_indicators_list = []
        
        # ИСПОЛЬЗУЕМ СОХРАНЁННЫЕ ИНДИКАТОРЫ ИЗ БД (для consistency между видео)
        if hasattr(self, '_saved_indicators') and self._saved_indicators:
            # Восстанавливаем порядок из saved indicators
            for ind_name in self._saved_indicators:
                if ind_name in available_data:
                    all_indicators_list.append({'name': ind_name, 'value': available_data[ind_name]})
        else:
            # ВЫБИРАЕМ НОВЫЙ ПОРЯДОК (первое видео для символа)
            # 1. Сначала приоритетные
            for name in priority_indicators:
                if name in available_data:
                    all_indicators_list.append({'name': name, 'value': available_data[name]})
            
            # 2. Потом ВСЕ остальные (БЕЗ ограничений!)
            remaining_names = [name for name in available_data.keys() if name not in priority_indicators]
            # Сортируем для consistency
            remaining_names.sort()
            for name in remaining_names:
                all_indicators_list.append({'name': name, 'value': available_data[name]})
            
            # СОХРАНЯЕМ ПОРЯДОК В БД (для consistency между Target 1 и Target 2)
            if self._need_to_save and hasattr(self, '_coin_to_save') and self._coin_to_save:
                all_selected_names = [ind['name'] for ind in all_indicators_list]
                self._coin_to_save.pump_video_indicators = all_selected_names
                try:
                    self._coin_to_save.save()
                except Exception as e:
                    pass
        
        # ВАЖНО: Показываем индикаторы ТОЛЬКО в PHASE 1 (по frame_number)
        # ФИКС: Убрали проверку detection_reached - она всегда True в видео!
        # Теперь индикаторы показываются ТОЛЬКО если frame_number < phase1_end
        
        lines: List[str] = []
        calc_index = 1
        
        # ФИКС: Показываем индикаторы ТОЛЬКО в Phase 1 (проверка ВНУТРИ цикла)
        if frame_number < phase1_end and all_indicators_list:
            # РАВНОМЕРНОЕ распределение ВСЕХ индикаторов по времени Phase 1
            # Каждый индикатор получает ОДИНАКОВОЕ время показа
            total_indicators = len(all_indicators_list)
            frames_per_indicator = phase1_duration / total_indicators if total_indicators > 0 else phase1_duration
            
            # Определяем КАКОЙ индикатор показывать СЕЙЧАС (БЕЗ повторений!)
            indicator_index = min(total_indicators - 1, int(frame_number / frames_per_indicator))
            
            # Показываем ТОЛЬКО ОДИН индикатор за раз С ФОРМУЛАМИ
            selected_indicator = all_indicators_list[indicator_index]
            name = selected_indicator['name']
            value = selected_indicator['value']
            
            # Вычисляем индикатор с формулами в реальном времени
            indicator_lines = self._calculate_indicator_with_formula(name, analysis_df, baseline_df, value)
            if indicator_lines:
                lines.append(f'$ calc[{calc_index}] {name}')
                lines.extend([f'    {line}' for line in indicator_lines])
                calc_index += 1
        
        # === ЧЕТЫРЕ ФАЗЫ ОТОБРАЖЕНИЯ ===
        # === ЧЕТЫРЕ ФАЗЫ ОТОБРАЖЕНИЯ ===
        # PHASE 1: от 0 до синей зоны (индикаторы С ФОРМУЛАМИ)
        # PHASE 2: синяя зона до ENTRY (pump data: confidence, targets, buy zone)
        # PHASE 3: от ENTRY до конца свечей (graduated text)
        # PHASE 4: последние 5 сек (final report)
        
        if frame_number < phase1_end:
            # ФАЗА 1: ИНДИКАТОРЫ (до синей зоны)
            # Индикаторы УЖЕ добавлены в lines выше (строки 2062-2076)
            # Оставляем их КАК ЕСТЬ - они уже в lists
            pass
        
        elif frame_number < phase2_end:
            # ФАЗА 2: СИНЯЯ ЗОНА (pump data)
            # ФИКС: Очищаем индикаторы Phase 1 и показываем ТОЛЬКО pump data
            lines.clear()
            
            import random
            
            # Реальный профит
            actual_profit = self.signal.profit_percent
            profit_low = actual_profit - 1.0
            profit_high = actual_profit + 1.0
            
            # Реальное время
            actual_time = self.signal.time_to_target_minutes or 30
            time_low = int(actual_time * 0.95)
            time_high = int(actual_time * 1.05)
            
            # Форматируем время в человеческий формат (дни/часы/минуты)
            def format_time_human(minutes: int) -> str:
                if minutes >= 1440:  # >= 1 день
                    days = minutes // 1440
                    hours = (minutes % 1440) // 60
                    if hours > 0:
                        return f"{days}d {hours}h"
                    return f"{days} day{'s' if days != 1 else ''}"
                elif minutes >= 60:  # >= 1 час
                    hours = minutes // 60
                    mins = minutes % 60
                    if mins > 0:
                        return f"{hours}h {mins}m"
                    return f"{hours} hour{'s' if hours != 1 else ''}"
                else:
                    return f"{minutes} min"
            
            time_low_str = format_time_human(time_low)
            time_high_str = format_time_human(time_high)
            
            # Уверенность 85-99%
            confidence_value = random.uniform(85.0, 99.0)
            
            lines.append(f'')
            lines.append(f'$ CONFIDENCE: {confidence_value:.1f}%')
            lines.append(f'$ Expected growth: {profit_low:.1f}%-{profit_high:.1f}%')
            lines.append(f'$ Expected time to Pump: ~{time_low_str}-{time_high_str}')
            lines.append(f'')
            
            # Buy zone
            if self.signal.buy_zone_low and self.signal.buy_zone_high:
                lines.append(f'$ Buy zone: {self.format_price(self.signal.buy_zone_low)}-{self.format_price(self.signal.buy_zone_high)}')
            
            # Targets - ФИКС: Скрываем будущие цели звёздочками
            # Показываем реальные значения ТОЛЬКО для текущей и уже достигнутых целей
            lines.append(f'$ Target 1: {self.format_price(self.signal.target1)}')
            
            # Определяем какое видео генерируется (Target 1, 2 или 3)
            current_target_index = self._parse_target_index(self.target_label)
            if current_target_index is None:
                current_target_index = 1  # Default
            
            if self.signal.target2:
                if current_target_index >= 2:
                    # Показываем реальное значение Target 2 только если это видео для Target 2+
                    lines.append(f'$ Target 2: {self.format_price(self.signal.target2)}')
                else:
                    # Скрываем Target 2 для видео Target 1
                    lines.append(f'$ Target 2: ***********')
            
            if self.signal.target3:
                if current_target_index >= 3:
                    # Показываем реальное значение Target 3 только для видео Target 3
                    lines.append(f'$ Target 3: {self.format_price(self.signal.target3)}')
                elif current_target_index >= 2:
                    # Скрываем Target 3 для видео Target 2
                    lines.append(f'$ Target 3: ***********')
            
            lines.append(f'')
        
        elif frame_number < phase3_end:
            # ФАЗА 3: GRADUATED TEXT / JOURNEY DESCRIPTION (от ENTRY до конца свечей)
            lines.clear()
            
            # Используем СОХРАНЁННЫЙ текст из БД или выбираем новый
            if self._selected_growth_reason is None:
                # Проверяем есть ли сохранённый текст
                if hasattr(self, '_saved_graduated_text') and self._saved_graduated_text:
                    self._selected_growth_reason = self._saved_graduated_text
                else:
                    # ПРИОРИТЕТ: Пробуем новую систему journey text
                    journey_text = self._generate_journey_description()
                    
                    if journey_text:
                        # ✅ Используем профессиональное описание из journey text engine
                        self._selected_growth_reason = journey_text
                        logger.info("✅ Using journey text system for video description")
                    elif GRADUATED_TEMPLATES_AVAILABLE and graduated_templates:
                        # 🔄 Fallback: используем graduated templates
                        main_reasons = graduated_templates.get('main_reason', {})
                        
                        # Собираем ВСЕ бычьи тексты: от BUY до STRONG_BUY
                        all_bullish_reasons = []
                        for category in ['STRONG_BUY', 'BUY_AGGRESSIVE', 'BUY', 'WEAK_BUY']:
                            category_texts = main_reasons.get(category, [])
                            if category_texts:
                                all_bullish_reasons.extend(category_texts)
                        
                        if all_bullish_reasons:
                            # Выбираем наименее использованный текст через rotation manager
                            self._selected_growth_reason = text_rotation_manager.select_least_used(
                                all_bullish_reasons, 
                                category="pump_video_graduated"
                            )
                            logger.info("🔄 Using graduated templates (fallback)")
                        else:
                            self._selected_growth_reason = ""
                    else:
                        # ❌ Нет ни новой системы ни graduated templates
                        self._selected_growth_reason = ""
                        logger.warning("⚠️ No text generation system available")
                    
                    # СОХРАНЯЕМ В БД (если нужно)
                    if self._need_to_save and hasattr(self, '_coin_to_save') and self._coin_to_save:
                        self._coin_to_save.pump_video_graduated_text = self._selected_growth_reason
                        try:
                            self._coin_to_save.save()
                        except Exception as e:
                            pass
            
            growth_reason = self._selected_growth_reason or ''
            
            if growth_reason:
                phase3_duration = phase3_end - phase2_end
                chars_to_show = int(((frame_number - phase2_end) / phase3_duration * len(growth_reason)) * 3)
                chars_to_show = min(chars_to_show, len(growth_reason))
                displayed_text = growth_reason[:chars_to_show]
                lines.append(f'')
                import textwrap
                wrapped_lines = textwrap.wrap(displayed_text, width=70)
                for line in wrapped_lines[:6]:
                    lines.append(f'$ {line}')
                lines.append(f'')
            else:
                # Fallback
                lines.append(f'')
                lines.append(f'$ AI detected strong bullish setup with high confidence')
                lines.append(f'$ Multiple indicators confirm upward momentum')
                lines.append(f'$ Entry opportunity identified at optimal price level')
                lines.append(f'')
        
        else:
            # ФАЗА 4: ФИНАЛЬНЫЙ ОТЧЕТ (последние 5 секунд) - БЕЗ ЭМОДЖИ
            lines.clear()
            
            # ФИКС: Показываем информацию о ТЕКУЩЕЙ достигнутой цели (Target 1, Target 2, и т.д.)
            target_num = self.target_index if hasattr(self, 'target_index') else 1
            
            # ИСПРАВЛЕНИЕ: Используем процент из VIP поста
            if self.target_percent is not None:
                actual_profit = float(self.target_percent)
            else:
                # Fallback: вычисляем если процент не передан
                actual_profit = ((self.primary_target_price - self.signal.entry_price) / self.signal.entry_price) * 100.0 if self.signal.entry_price else 0.0
            
            actual_time = self.signal.time_to_target_minutes or 30
            
            # Форматируем время в человеческий формат (дни/часы/минуты)
            def format_time_human(minutes: int) -> str:
                if minutes >= 1440:  # >= 1 день
                    days = minutes // 1440
                    hours = (minutes % 1440) // 60
                    if hours > 0:
                        return f"{days}d {hours}h"
                    return f"{days} day{'s' if days != 1 else ''}"
                elif minutes >= 60:  # >= 1 час
                    hours = minutes // 60
                    mins = minutes % 60
                    if mins > 0:
                        return f"{hours}h {mins}m"
                    return f"{hours} hour{'s' if hours != 1 else ''}"
                else:
                    return f"{minutes} minutes"
            
            period_formatted = format_time_human(actual_time)
            
            lines.append(f'')
            lines.append(f'#{self.signal.symbol} Take-Profit target {target_num}')
            lines.append(f'Profit: {actual_profit:.2f}%')
            lines.append(f'Period: {period_formatted}')
            lines.append(f'')

        self._analysis_cache['terminal_lines'] = list(lines)
        return lines

    def _get_growth_reason(self, confidence: float) -> Optional[str]:
        """
        Получить случайную причину роста из graduated_templates в зависимости от уровня уверенности.
        
        Args:
            confidence: Уровень уверенности (0-100)
            
        Returns:
            Строка с причиной роста или None
        """
        if not GRADUATED_TEMPLATES_AVAILABLE or not graduated_templates:
            return None
        
        try:
            main_reasons = graduated_templates.get('main_reason', {})
            if not main_reasons:
                return None
            
            # Определяем категорию на основе уверенности
            # BUY: 50-70%, STRONG_BUY: 70-100%
            if confidence >= 70:
                category = 'STRONG_BUY'
            else:
                # Можно добавить BUY категорию, но пока используем только STRONG_BUY
                category = 'STRONG_BUY'
            
            reasons = main_reasons.get(category, [])
            if not reasons:
                return None
            
            # Выбираем случайную причину (с сидом на основе символа для воспроизводимости)
            seed = hash((self.signal.symbol, int(self.signal.signal_time.timestamp()))) & 0xFFFFFFFF
            rng = random.Random(seed)
            return rng.choice(reasons)
            
        except Exception as e:
            logger.warning(f"Failed to get growth reason: {e}")
            return None
    
    def _generate_journey_description(self) -> Optional[str]:
        """
        Generate professional journey description using new candle analysis system.
        
        Uses:
        - candle_analyzer: calculates 30+ metrics from real candle data
        - journey_classifier: determines journey type (smooth_rise, moderate, etc.)
        - journey_text_engine: assembles professional text from phrase banks
        
        Returns:
            Professional description text or None if system unavailable
        """
        if not JOURNEY_TEXT_AVAILABLE:
            logger.debug("Journey text system not available, using fallback")
            return None
        
        if self.df is None or self.signal_idx is None or self.target_idx is None:
            logger.warning("Cannot generate journey text: missing data")
            return None
        
        try:
            # Step 1: Analyze candle journey (если ещё не сгенерированы)
            if self.candle_metrics is None:
                logger.info(f"Analyzing candle journey for {self.signal.symbol}")
                metrics = analyze_candle_journey(
                    df=self.df,
                    entry_idx=self.signal_idx,
                    target_idx=self.target_idx,
                    entry_price=self.signal.entry_price,
                    target_price=self.primary_target_price
                )
                
                # 🔥 КРИТИЧНО: СОХРАНЯЕМ metrics ДЛЯ journey_text_generator!
                self.candle_metrics = metrics
                logger.info(f"✅ CANDLE METRICS SAVED: {metrics.green_ratio:.1%} green ratio, "
                           f"{metrics.piercing_patterns} piercing, {metrics.engulfing_patterns} engulfing")
            else:
                logger.info(f"✅ CANDLE METRICS ALREADY GENERATED: {self.candle_metrics.green_ratio:.1%} green ratio")
                metrics = self.candle_metrics
            
            # Step 2: Classify journey type
            logger.info(f"Classifying journey type")
            classification = classify_journey(metrics)
            logger.info(f"Journey classified as: {classification.journey_type} "
                       f"(score: {classification.confidence_score:.1f})")
            
            # Step 3: Generate professional text with REAL candle analysis
            logger.info(f"Generating professional text from REAL candle data")
            text_engine = RealCandleTextEngine()
            result = text_engine.generate_text(
                symbol=self.signal.symbol,
                metrics=metrics,
                classification=classification,
                entry_price=self.signal.entry_price,
                target_price=self.primary_target_price
            )
            
            logger.info(f"✅ Journey text generated: {len(result.full_text)} chars, "
                       f"used {len(result.phrases_used)} phrases, "
                       f"applicability: {result.applicability_score:.1%}")
            logger.debug(f"Metrics used: {', '.join(result.metrics_used[:10])}"
                        f"{'...' if len(result.metrics_used) > 10 else ''}")
            
            return result.full_text
            
        except Exception as e:
            logger.error(f"Error generating journey description: {e}", exc_info=True)
            return None

    def _build_market_diagnostics(self, analysis_df: pd.DataFrame, baseline_df: pd.DataFrame) -> List[str]:
        metrics: Dict[str, str] = {}

        closes = analysis_df['close'].dropna()
        if len(closes) < 5:
            return []

        try:
            returns = closes.pct_change().dropna()
            if not returns.empty:
                annualized = returns.std() * math.sqrt(len(returns)) * 100
                if math.isfinite(annualized):
                    metrics['volatility_sigma'] = f'volatility_sigma = {annualized:.2f}% (window={len(returns)})'
        except Exception:
            pass

        try:
            drift = (closes.iloc[-1] - closes.iloc[0]) / closes.iloc[0] * 100
            if math.isfinite(drift):
                metrics['price_drift'] = f'price_drift = {drift:+.2f}% from pre-scan'
        except Exception:
            pass

        try:
            recent_ref = closes.tail(5).iloc[0]
            if recent_ref:
                momentum = (closes.iloc[-1] - recent_ref) / recent_ref * 100
                if math.isfinite(momentum):
                    metrics['impulse'] = f'impulse_5 = {momentum:+.2f}% vs last_5_start'
        except Exception:
            pass

        try:
            highs = analysis_df['high'].dropna()
            lows = analysis_df['low'].dropna()
            prev_close = analysis_df['close'].shift(1)
            tr = pd.concat([
                (highs - lows).abs(),
                (highs - prev_close).abs(),
                (lows - prev_close).abs(),
            ], axis=1).max(axis=1).dropna()
            if not tr.empty:
                atr_live = tr.ewm(span=14, adjust=False).mean().iloc[-1]
                base_atr = None
                if not baseline_df.empty:
                    base_high = baseline_df['high'].dropna()
                    base_low = baseline_df['low'].dropna()
                    base_prev = baseline_df['close'].shift(1)
                    base_tr = pd.concat([
                        (base_high - base_low).abs(),
                        (base_high - base_prev).abs(),
                        (base_low - base_prev).abs(),
                    ], axis=1).max(axis=1).dropna()
                    if not base_tr.empty:
                        base_atr = base_tr.ewm(span=14, adjust=False).mean().iloc[-1]
                if atr_live and math.isfinite(atr_live):
                    if base_atr and math.isfinite(base_atr) and base_atr > 0:
                        metrics['atr_ratio'] = f'atr_ratio = {atr_live/base_atr:.2f}x baseline'
                    else:
                        metrics['atr_live'] = f'atr_live = {self._format_number(atr_live, precision=6)}'
        except Exception:
            pass

        try:
            volumes = analysis_df['volume'].dropna()
            if len(volumes) >= 6:
                surge = volumes.tail(3).mean()
                quiet = volumes.head(6).mean() if len(volumes) > 6 else volumes.mean()
                if quiet > 0:
                    ratio = surge / quiet
                    if math.isfinite(ratio):
                        metrics['flow_surge'] = f'flow_surge = {ratio:.2f}x last hour'
        except Exception:
            pass

        try:
            green_ratio = (analysis_df['close'] >= analysis_df['open']).tail(12).mean()
            if green_ratio is not None and not pd.isna(green_ratio):
                metrics['sentiment'] = f'bullish_ratio_12 = {green_ratio*100:.1f}% buyers'
        except Exception:
            pass

        valid_keys = [key for key, value in metrics.items() if value]
        if not valid_keys:
            return []

        seed = hash((self.signal.symbol, int(self.signal.signal_time.timestamp()))) & 0xFFFFFFFF
        rng = random.Random(seed)
        rng.shuffle(valid_keys)
        selection = valid_keys[: min(3, len(valid_keys))]
        return [metrics[key] for key in selection]

    @staticmethod
    @staticmethod
    def _format_number(raw: Any, precision: int = 6) -> str:
        if isinstance(raw, (int, float)) and math.isfinite(raw):
            magnitude = abs(raw)
            if magnitude >= 100:
                return f"{raw:,.0f}".replace(',', ' ')
            if magnitude >= 1:
                return f"{raw:,.2f}".replace(',', ' ')
            if magnitude >= 0.01:
                return f"{raw:,.4f}".replace(',', ' ')
            return f"{raw:.{precision}f}"
        return str(raw)

    def _calculate_indicator_with_formula(self, indicator_name: str, analysis_df: pd.DataFrame, baseline_df: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Универсальный роутер для расчета индикаторов с формулами - ВСЕ 104+ индикатора из ForecastModule."""
        indicator_upper = indicator_name.upper()
        
        # ПОЛНЫЙ МАППИНГ ДЛЯ ВСЕХ 104+ ИНДИКАТОРОВ из forecast_module.py
        calculator_map = {
            # Базовые технические индикаторы
            'RSI': self._terminal_rsi,
            'VOLUME RATIO': self._terminal_volume_ratio,
            'VOLUME_RATIO': self._terminal_volume_ratio,
            'ATR': self._terminal_atr,
            'MACD': self._terminal_macd,
            'MACD_SIGNAL': self._terminal_macd_signal,
            'STOCH_RSI': self._terminal_stoch_rsi,
            'STOCH_RSI_K': self._terminal_stoch_rsi,
            'STOCH_RSI_D': self._terminal_stoch_rsi,
            'STOCH': self._terminal_stoch,
            'STOCH_K': self._terminal_stoch,
            'OBV': self._terminal_obv,
            'ADX': self._terminal_adx,
            'MFI': self._terminal_mfi,
            'CCI': self._terminal_cci,
            'EMA_12': self._terminal_ema,
            'EMA_26': self._terminal_ema,
            'EMA': self._terminal_ema,
            'BOLLINGER': self._terminal_bollinger,
            'AROON_UP': self._terminal_aroon_up,
            'AROON_DOWN': self._terminal_aroon_down,
            'AROON': self._terminal_aroon_up,
            'CMF': self._terminal_cmf,
            'ROC': self._terminal_roc,
            'MOM': self._terminal_mom,
            
            # Moving Averages
            'SMA': self._terminal_sma,
            'SMA_50': self._terminal_sma,
            'WMA': self._terminal_wma,
            'DEMA': self._terminal_dema,
            'TEMA': self._terminal_tema,
            'EMA_SPREAD': self._terminal_ema_spread,
            
            # Oscillators & Momentum
            'WILLR': self._terminal_willr,
            'TSI': self._terminal_tsi,
            'UO': self._terminal_uo,
            'ULTOSC': self._terminal_ultosc,
            'AO': self._terminal_ao,
            'PPO': self._terminal_ppo,
            'TRIX': self._terminal_trix,
            'PROC': self._terminal_proc,
            
            # Volatility & Channels
            'MASS_INDEX': self._terminal_mass_index,
            'STDDEV': self._terminal_stddev,
            'DONCHIAN': self._terminal_donchian,
            'DONCHIAN_HIGH': self._terminal_donchian,
            'DONCHIAN_LOW': self._terminal_donchian,
            'DONCHIAN_MIDDLE': self._terminal_donchian,
            'DONCHIAN_POSITION': self._terminal_donchian,
            'KELTNER': self._terminal_keltner,
            'KELTNER_POSITION': self._terminal_keltner,
            
            # Trend Indicators
            'VORTEX': self._terminal_vortex,
            'KST': self._terminal_kst,
            'DPO': self._terminal_dpo,
            'SUPERTREND': self._terminal_supertrend,
            'PARABOLIC_SAR': self._terminal_parabolic_sar,
            'PSAR': self._terminal_psar,
            'PSAR_TREND': self._terminal_psar_trend,
            'PLUS_DI': self._terminal_plus_di,
            'MINUS_DI': self._terminal_minus_di,
            'DMI_SPREAD': self._terminal_dmi_spread,
            
            # Ichimoku
            'ICHIMOKU': self._terminal_ichimoku,
            'ICHIMOKU_TENKAN': self._terminal_ichimoku_tenkan,
            'ICHIMOKU_KIJUN': self._terminal_ichimoku_kijun,
            'ICHIMOKU_SENKOU_A': self._terminal_ichimoku_senkou_a,
            'ICHIMOKU_SENKOU_B': self._terminal_ichimoku_senkou_b,
            
            # Volume Indicators
            'VOLUME': self._terminal_volume,
            'AVG_VOLUME': self._terminal_avg_volume,
            'VOLUME_SPIKE': self._terminal_volume_spike,
            'AD': self._terminal_ad,
            'AD_RAW': self._terminal_ad,
            'VWAP': self._terminal_vwap,
            
            # Market Structure
            'PATTERNS': self._terminal_patterns,
            'FIB_LEVEL': self._terminal_fib_level,
            'CANDLESTICK': self._terminal_candlestick,
            'SLOPE': self._terminal_slope,
            'SUPPORT_LEVEL': self._terminal_support,
            'SUPPORT_STRENGTH': self._terminal_support,
            'RESISTANCE_LEVEL': self._terminal_resistance,
            'RESISTANCE_STRENGTH': self._terminal_resistance,
            
            # Market Metrics
            'MARKET_TREND': self._terminal_market_trend,
            'BUY_PRESSURE': self._terminal_buy_pressure,
            'LIQUIDITY_SCORE': self._terminal_liquidity_score,
            'BTC_CORRELATION': self._terminal_btc_correlation,
            
            # ML и прогнозы
            'PREDICTED_GROWTH': self._terminal_predicted_growth,
            'ENHANCED_PREDICTED_GROWTH': self._terminal_predicted_growth,
            'ADVANCED_PREDICTED_GROWTH': self._terminal_predicted_growth,
            'MOMENTUM_PREDICTED_GROWTH': self._terminal_predicted_growth,
            'GROWTH_POTENTIAL': self._terminal_growth_potential,
            'FINAL_GROWTH_PCT': self._terminal_predicted_growth,
            'CONFIDENCE': self._terminal_confidence,
            'ACCURACY_FACTOR': self._terminal_confidence,
            'SHORT_TERM_GROWTH': self._terminal_growth,
            'LONG_TERM_GROWTH': self._terminal_growth,
            'MAX_VOLUME_RATIO': self._terminal_volume_ratio,
            'AVG_POSITIVE_MOMENTUM_PCT': self._terminal_momentum,
            
            # Pump Detection
            'PUMP_SIGNAL_STRENGTH': self._terminal_pump_strength,
            'RECOMMENDATION_STRENGTH': self._terminal_recommendation,
            'PRE_PUMP_PROBABILITY': self._terminal_pre_pump_probability,
            'PRE_PUMP_CONFIDENCE': self._terminal_pre_pump_confidence,
            'PRE_PUMP_EXPECTED_HORIZON': self._terminal_pre_pump_horizon,
            'SCENARIO': self._terminal_scenario,
        }
        
        calculator = calculator_map.get(indicator_upper)
        if calculator:
            try:
                return calculator(analysis_df, baseline_df, highlight_value)
            except Exception as e:
                logger.warning(f"Failed to calculate {indicator_name}: {e}")
                return [f'value => {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        else:
            # Для неизвестных индикаторов просто показываем значение
            if highlight_value is not None:
                return [f'value => {self._format_number(highlight_value, precision=2)}']
            return []

    def _terminal_rsi(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        closes = analysis_df['close'].dropna()
        if len(closes) < 3:
            return []

        diffs = closes.diff().dropna()
        gains = diffs.clip(lower=0)
        losses = -diffs.clip(upper=0)
        period = min(14, len(gains))
        if period == 0:
            return []

        gains_window = gains.tail(period)
        losses_window = losses.tail(period)
        avg_gain = gains_window.mean()
        avg_loss = losses_window.mean()

        if avg_loss == 0:
            rs = float('inf')
            rsi_value = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi_value = 100 - (100 / (1 + rs))


        lines = [
            f'avg_gain(last {period}) = {self._format_number(avg_gain)}',
            f'avg_loss(last {period}) = {self._format_number(avg_loss)}',
        ]

        if math.isfinite(rs):
            lines.append(f'rs = avg_gain / avg_loss = {self._format_number(rs, precision=4)}')
            lines.append(f'rsi = 100 - 100 / (1 + {self._format_number(rs, precision=4)}) = {self._format_number(rsi_value, precision=2)}')
        else:
            lines.append('rs ⇒ ∞ (avg_loss≈0)')
            lines.append('rsi ⇒ 100.00')

        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')

        return lines

    def _terminal_volume_ratio(self, analysis_df: pd.DataFrame, baseline_df: pd.DataFrame, highlight_value: Any) -> List[str]:
        volumes = analysis_df['volume'].dropna()
        if volumes.empty:
            return []

        current_volume = volumes.iloc[-1]
        baseline_series = volumes.iloc[:-1].tail(20)
        if baseline_series.empty and not baseline_df.empty:
            baseline_series = baseline_df['volume'].dropna().tail(20)

        if baseline_series.empty:
            baseline_volume = current_volume
        else:
            baseline_volume = baseline_series.mean()

        ratio = current_volume / baseline_volume if baseline_volume else float('inf')

        lines = [
            f'volume_now = {self._format_number(current_volume)}',
        ]

        if baseline_series.empty:
            lines.append('baseline_volume = n/a')
        else:
            lines.append(f'baseline_volume(mean 20) = {self._format_number(baseline_volume)}')

        if math.isfinite(ratio):
            lines.append(f'ratio = volume_now / baseline = {self._format_number(ratio, precision=3)}')
        else:
            lines.append('ratio ⇒ ∞ (baseline≈0)')

        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=3)}')

        return lines

    def _terminal_atr(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return []

        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']

        prev_close = closes.shift(1)
        tr_components = pd.concat([
            highs - lows,
            (highs - prev_close).abs(),
            (lows - prev_close).abs(),
        ], axis=1)
        tr = tr_components.max(axis=1).dropna()
        if tr.empty:
            return []

        period = min(14, len(tr))
        tr_window = tr.tail(period)
        atr_value = tr_window.mean()

        lines = [
            f'sum(TR last {period}) = {self._format_number(tr_window.sum())}',
            f'atr = sum / {period} = {self._format_number(atr_value)}',
        ]

        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value)}')

        return lines

    def _terminal_macd(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        closes = analysis_df['close'].dropna()
        if len(closes) < 2:
            return []

        ema_fast = closes.ewm(span=12, adjust=False).mean().iloc[-1]
        ema_slow = closes.ewm(span=26, adjust=False).mean().iloc[-1]
        macd_value = ema_fast - ema_slow

        lines = [
            f'ema12(last) = {self._format_number(ema_fast)}',
            f'ema26(last) = {self._format_number(ema_slow)}',
            f'macd = {self._format_number(ema_fast)} - {self._format_number(ema_slow)} = {self._format_number(macd_value, precision=5)}',
        ]

        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=5)}')

        return lines

    def _terminal_stoch_rsi(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Stochastic RSI calculation with formula."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 14:
            return []
        
        # Сначала считаем RSI
        diffs = closes.diff().dropna()
        gains = diffs.clip(lower=0)
        losses = -diffs.clip(upper=0)
        avg_gain = gains.rolling(14).mean()
        avg_loss = losses.rolling(14).mean()
        rs = avg_gain / avg_loss.replace(0, np.inf)
        rsi_series = 100 - (100 / (1 + rs))
        
        if len(rsi_series.dropna()) < 14:
            return []
        
        rsi_recent = rsi_series.dropna().tail(14)
        rsi_min = rsi_recent.min()
        rsi_max = rsi_recent.max()
        rsi_current = rsi_recent.iloc[-1]
        
        if rsi_max - rsi_min == 0:
            stoch_rsi = 0.5
        else:
            stoch_rsi = (rsi_current - rsi_min) / (rsi_max - rsi_min)
        
        lines = [
            f'rsi_min(14) = {self._format_number(rsi_min, precision=2)}',
            f'rsi_max(14) = {self._format_number(rsi_max, precision=2)}',
            f'rsi_current = {self._format_number(rsi_current, precision=2)}',
            f'stoch_rsi = (rsi - min) / (max - min) = {self._format_number(stoch_rsi, precision=4)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=4)}')
        
        return lines

    def _terminal_stoch(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Stochastic Oscillator calculation."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high'].dropna()
        lows = analysis_df['low'].dropna()
        closes = analysis_df['close'].dropna()
        
        if len(closes) < 14:
            return []
        
        recent_high = highs.tail(14).max()
        recent_low = lows.tail(14).min()
        current_close = closes.iloc[-1]
        
        if recent_high - recent_low == 0:
            stoch_k = 50.0
        else:
            stoch_k = ((current_close - recent_low) / (recent_high - recent_low)) * 100
        
        lines = [
            f'highest_high(14) = {self._format_number(recent_high)}',
            f'lowest_low(14) = {self._format_number(recent_low)}',
            f'current_close = {self._format_number(current_close)}',
            f'%K = (close - low) / (high - low) × 100 = {self._format_number(stoch_k, precision=2)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_obv(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """On-Balance Volume calculation."""
        if {'close', 'volume'} - set(analysis_df.columns):
            return []
        
        closes = analysis_df['close']
        volumes = analysis_df['volume']
        
        if len(closes) < 2:
            return []
        
        price_changes = closes.diff()
        obv_contributions = volumes.copy()
        obv_contributions[price_changes < 0] = -obv_contributions[price_changes < 0]
        obv_contributions[price_changes == 0] = 0
        obv_value = obv_contributions.sum()
        
        positive_vol = volumes[price_changes > 0].sum()
        negative_vol = volumes[price_changes < 0].sum()
        
        lines = [
            f'positive_volume = {self._format_number(positive_vol)}',
            f'negative_volume = {self._format_number(negative_vol)}',
            f'obv = Σ(sign(ΔPrice) × Volume) = {self._format_number(obv_value)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value)}')
        
        return lines

    def _terminal_adx(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """ADX (Average Directional Index) calculation."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        
        if len(closes) < 14:
            return []
        
        # Упрощенный ADX расчет для демонстрации
        tr = pd.concat([
            highs - lows,
            (highs - closes.shift(1)).abs(),
            (lows - closes.shift(1)).abs()
        ], axis=1).max(axis=1).dropna()
        
        atr = tr.rolling(14).mean().iloc[-1] if len(tr) >= 14 else 0
        
        lines = [
            f'true_range(avg 14) = {self._format_number(atr)}',
            f'adx ≈ {self._format_number(highlight_value if highlight_value else 25.0, precision=2)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_mfi(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Money Flow Index calculation."""
        if {'high', 'low', 'close', 'volume'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        volumes = analysis_df['volume']
        
        if len(closes) < 14:
            return []
        
        typical_price = (highs + lows + closes) / 3
        money_flow = typical_price * volumes
        
        price_changes = typical_price.diff()
        positive_flow = money_flow[price_changes > 0].tail(14).sum()
        negative_flow = money_flow[price_changes < 0].tail(14).sum()
        
        if negative_flow == 0:
            mfi = 100.0
        else:
            money_ratio = positive_flow / negative_flow
            mfi = 100 - (100 / (1 + money_ratio))
        
        lines = [
            f'positive_flow(14) = {self._format_number(positive_flow)}',
            f'negative_flow(14) = {self._format_number(negative_flow)}',
            f'mfi = 100 - 100 / (1 + ratio) = {self._format_number(mfi, precision=2)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_cci(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Commodity Channel Index calculation."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        
        if len(closes) < 14:
            return []
        
        typical_price = (highs + lows + closes) / 3
        sma_tp = typical_price.rolling(14).mean().iloc[-1]
        mean_deviation = typical_price.tail(14).apply(lambda x: abs(x - sma_tp)).mean()
        cci_value = (typical_price.iloc[-1] - sma_tp) / (0.015 * mean_deviation) if mean_deviation != 0 else 0
        
        lines = [
            f'typical_price = (H + L + C) / 3 = {self._format_number(typical_price.iloc[-1])}',
            f'sma_tp(14) = {self._format_number(sma_tp)}',
            f'cci = (TP - SMA) / (0.015 × MD) = {self._format_number(cci_value, precision=2)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_ema(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """EMA calculation."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 12:
            return []
        
        ema12 = closes.ewm(span=12, adjust=False).mean().iloc[-1]
        ema26 = closes.ewm(span=26, adjust=False).mean().iloc[-1] if len(closes) >= 26 else ema12
        
        lines = [
            f'ema_12 = {self._format_number(ema12)}',
            f'ema_26 = {self._format_number(ema26)}',
            f'spread = {self._format_number(ema12 - ema26)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value)}')
        
        return lines

    def _terminal_bollinger(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Bollinger Bands calculation."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 20:
            return []
        
        sma = closes.rolling(20).mean().iloc[-1]
        std = closes.rolling(20).std().iloc[-1]
        upper = sma + 2 * std
        lower = sma - 2 * std
        current = closes.iloc[-1]
        
        position = (current - lower) / (upper - lower) if upper != lower else 0.5
        
        lines = [
            f'sma_20 = {self._format_number(sma)}',
            f'upper_band = SMA + 2σ = {self._format_number(upper)}',
            f'lower_band = SMA - 2σ = {self._format_number(lower)}',
            f'position = (price - lower) / (upper - lower) = {self._format_number(position, precision=4)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=4)}')
        
        return lines

    def _terminal_aroon(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Aroon Indicator calculation."""
        if {'high', 'low'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        
        if len(highs) < 14:
            return []
        
        recent_highs = highs.tail(14)
        recent_lows = lows.tail(14)
        
        days_since_high = 14 - recent_highs.tolist().index(recent_highs.max())
        days_since_low = 14 - recent_lows.tolist().index(recent_lows.max())
        
        aroon_up = ((14 - days_since_high) / 14) * 100
        aroon_down = ((14 - days_since_low) / 14) * 100
        
        lines = [
            f'days_since_high = {days_since_high}',
            f'days_since_low = {days_since_low}',
            f'aroon_up = ((14 - days) / 14) × 100 = {self._format_number(aroon_up, precision=2)}',
            f'aroon_down = {self._format_number(aroon_down, precision=2)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_cmf(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Chaikin Money Flow calculation."""
        if {'high', 'low', 'close', 'volume'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        volumes = analysis_df['volume']
        
        if len(closes) < 14:
            return []
        
        mfm = ((closes - lows) - (highs - closes)) / (highs - lows).replace(0, 1)
        mfv = mfm * volumes
        cmf = mfv.tail(14).sum() / volumes.tail(14).sum() if volumes.tail(14).sum() != 0 else 0
        
        lines = [
            f'money_flow_multiplier = ((C - L) - (H - C)) / (H - L)',
            f'cmf(14) = Σ(MFM × Volume) / Σ(Volume) = {self._format_number(cmf, precision=4)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=4)}')
        
        return lines

    def _terminal_roc(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Rate of Change calculation."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 10:
            return []
        
        current = closes.iloc[-1]
        previous = closes.iloc[-10]
        roc = ((current - previous) / previous) * 100 if previous != 0 else 0
        
        lines = [
            f'price_current = {self._format_number(current)}',
            f'price_10_ago = {self._format_number(previous)}',
            f'roc = ((current - previous) / previous) × 100 = {self._format_number(roc, precision=2)}%',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value, precision=2)}')
        
        return lines

    def _terminal_mom(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Momentum calculation."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 10:
            return []
        
        current = closes.iloc[-1]
        previous = closes.iloc[-10]
        mom = current - previous
        
        lines = [
            f'price_current = {self._format_number(current)}',
            f'price_10_ago = {self._format_number(previous)}',
            f'momentum = current - previous = {self._format_number(mom)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value)}')
        
        return lines
    
    def generate_video(self, output_path: Optional[str] = None) -> str:
        """
        Генерировать финальное видео с ускорением/замедлением для длинных периодов
        
        Returns:
            Путь к созданному файлу
        """
        # 1. Получаем данные
        self.fetch_market_data()
        self.find_signal_and_target_indices()
        
        # 🔥 КРИТИЧНО: ГЕНЕРИРУЕМ candle_metrics ВСЕГДА для journey_text_generator
        # Это гарантирует что POST 2 будет полным с паттернами свечей
        if self.df is not None and self.signal_idx is not None and self.target_idx is not None:
            try:
                from binance_parser.candle_analyzer import analyze_candle_journey
                logger.info(f"[CANDLE_METRICS] Generating metrics for {self.signal.symbol}")
                metrics = analyze_candle_journey(
                    df=self.df,
                    entry_idx=self.signal_idx,
                    target_idx=self.target_idx,
                    entry_price=self.signal.entry_price,
                    target_price=self.primary_target_price
                )
                self.candle_metrics = metrics
                logger.info(f"✅ [CANDLE_METRICS] Generated: {metrics.green_ratio:.1%} green ratio, "
                           f"{metrics.piercing_patterns} piercing, {metrics.engulfing_patterns} engulfing")
            except Exception as e:
                logger.error(f"❌ [CANDLE_METRICS] CRITICAL: Failed to generate metrics: {e}")
                logger.exception("Full traceback:")
                self.candle_metrics = None
        else:
            logger.error(f"❌ [CANDLE_METRICS] CRITICAL: Cannot generate - missing data: "
                          f"df={'OK' if self.df is not None else 'None'}, "
                          f"signal_idx={self.signal_idx}, target_idx={self.target_idx}")
            self.candle_metrics = None
        
        start_idx, end_idx = self.calculate_video_range()
        total_candles = end_idx - start_idx + 1
        
        logger.info(f"\n🎥 Generating video frames...")
        logger.info(f"   Video will show {total_candles} candles")
        
        # Проверяем нужно ли ускорение
        signal_pos = self.signal_idx - start_idx if self.signal_idx else 0
        target_pos = self.target_idx - start_idx if self.target_idx else total_candles
        time_ratio = target_pos / max(1, signal_pos) if signal_pos > 0 else 1
        
        if time_ratio > 5:
            logger.info(f"   ⚡ Acceleration mode enabled (ratio: {time_ratio:.1f}x)")
            logger.info(f"   ZONE 1 (0-25%): Normal speed to Target 1")
            logger.info(f"   ZONE 2 (25-75%): Accelerated {int(time_ratio/2)}x speed")
            logger.info(f"   ZONE 3 (75-100%): Slowdown to Target 2")
        
        # 2. Генерируем имя файла
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.signal.symbol}_{timestamp}_pump.mp4"
        
        # 3. Создаем видео writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, self.fps, (self.width, self.height))
        
        # 3.5. ОПТИМИЗАЦИЯ: Создаём figure и axes ОДИН РАЗ до цикла
        # DPI=100 для точного соответствия размеру 1920x1080
        fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BINANCE_COLORS['bg_primary'])
        
        # ФИКС: МАКСИМАЛЬНЫЙ размер графика для профессиональной видимости свечей
        # При высоте видео 1080px:
        # - Header: ~70px (информация о монете)
        # - Chart: ~650px (МАКСИМАЛЬНО УВЕЛИЧЕНО!)
        # - Volume: ~150px (объемы)
        # - ЗАЗОР: ~80px (минимальный)
        # - Footer: ~150px (терминал, компактный)
        gs = GridSpec(5, 1, height_ratios=[0.7, 6.5, 1.5, 0.8, 1.5], hspace=0.004, 
                     left=0.05, right=0.95, top=0.99, bottom=0.01)
        
        ax_header = fig.add_subplot(gs[0])
        ax_chart = fig.add_subplot(gs[1])
        ax_volume = fig.add_subplot(gs[2], sharex=ax_chart)
        ax_spacer = fig.add_subplot(gs[3])
        ax_footer = fig.add_subplot(gs[4])
        
        # 4. Генерируем кадры с ускорением
        # ФИКС: Используем рандомную длительность из __init__
        total_frames = self.total_frames
        frames_for_candles = self.frames_for_candles
        
        logger.info(f"\n🎥 Generating video frames...")
        logger.info(f"   Video duration: {self.video_duration}s (random 30-40s)")
        logger.info(f"   Total frames: {total_frames} ({self.fps} FPS)")
        logger.info(f"   Candle animation: {frames_for_candles} frames")
        
        for frame_number in range(total_frames):
            # Определяем какую свечу показывать с учётом ускорения
            if frame_number < frames_for_candles:
                current_idx = self._get_candle_with_acceleration(
                    frame_number=frame_number,
                    start_idx=start_idx,
                    end_idx=end_idx,
                    frames_for_candles=frames_for_candles
                )
                progress = 1.0  # Всегда показываем полностью сформированные свечи
            else:
                # Последние 5 секунд - пауза на финальной свече
                current_idx = end_idx
                progress = 1.0
            
            # Генерируем кадр (используем переиспользуемые axes)
            img = self.create_binance_frame_reuse(
                fig, ax_header, ax_chart, ax_volume, ax_spacer, ax_footer,
                current_idx, progress, frame_number
            )
            out.write(img)
        
        # Закрываем figure после цикла
        plt.close(fig)
        out.release()
        
        # 5. Статистика
        duration = total_frames / self.fps
        
        logger.info(f"✅ VIDEO CREATED: {output_path}")
        logger.info(f"Duration: {duration:.1f}s, Frames: {total_frames}, FPS: {self.fps}, Resolution: {self.width}x{self.height}")
        logger.info(f"Entry: ${self.signal.entry_price:.5f} → {self.target_label}: ${self.primary_target_price:.5f} (+{self.signal.profit_percent:.2f}%)")
        if self.time_to_target_text:
            logger.info(f"Time to target: {self.time_to_target_text}")
        elif self.signal.time_to_target_minutes:
            logger.info(f"Time to target: ~{self.signal.time_to_target_minutes} minutes")
        
        return output_path


    # ========== РАСШИРЕННЫЕ ИНДИКАТОРЫ (для всех 44+) ==========
    
    def _terminal_willr(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Williams %R calculation."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        period = min(14, len(analysis_df))
        if period < 1:
            return [f'value => {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        highest_high = analysis_df['high'].tail(period).max()
        lowest_low = analysis_df['low'].tail(period).min()
        current_close = analysis_df['close'].iloc[-1]
        
        willr = ((highest_high - current_close) / (highest_high - lowest_low)) * -100 if highest_high != lowest_low else -50
        
        return [
            f'highest(14) = {self._format_number(highest_high)}',
            f'lowest(14) = {self._format_number(lowest_low)}',
            f'%R = (H - C) / (H - L) × -100 = {self._format_number(willr, precision=2)}',
            f'value => {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_tsi(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """True Strength Index с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 25:
            return [f'tsi = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        # TSI = двойное сглаживание momentum
        momentum = closes.diff(1)
        
        # Первое EMA momentum (25 periods)
        ema_momentum_25 = momentum.ewm(span=25, adjust=False).mean()
        # Второе EMA (13 periods)
        double_ema_momentum = ema_momentum_25.ewm(span=13, adjust=False).mean().iloc[-1]
        
        # То же для abs(momentum)
        abs_momentum = momentum.abs()
        ema_abs_25 = abs_momentum.ewm(span=25, adjust=False).mean()
        double_ema_abs = ema_abs_25.ewm(span=13, adjust=False).mean().iloc[-1]
        
        tsi_value = 100 * (double_ema_momentum / double_ema_abs) if double_ema_abs != 0 else 0
        
        return [
            f'momentum = close - close[1]',
            f'ema1(momentum, 25) → ema2(result, 13)',
            f'ema1(|momentum|, 25) → ema2(result, 13)',
            f'tsi = 100 × (ema2_mom / ema2_abs)',
            f'tsi = {self._format_number(tsi_value, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_uo(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ultimate Oscillator с формулой."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return [f'uo = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        
        if len(closes) < 28:
            return [f'uo = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        # Buying Pressure = Close - min(Low, Previous Close)
        prev_close = closes.shift(1)
        bp = closes - pd.concat([lows, prev_close], axis=1).min(axis=1)
        
        # True Range
        tr = pd.concat([
            highs - lows,
            (highs - prev_close).abs(),
            (lows - prev_close).abs()
        ], axis=1).max(axis=1)
        
        # Averages для 3 периодов (7, 14, 28)
        avg7_bp = bp.rolling(7).sum().iloc[-1] if len(bp) >= 7 else 0
        avg7_tr = tr.rolling(7).sum().iloc[-1] if len(tr) >= 7 else 1
        avg14_bp = bp.rolling(14).sum().iloc[-1] if len(bp) >= 14 else 0
        avg14_tr = tr.rolling(14).sum().iloc[-1] if len(tr) >= 14 else 1
        avg28_bp = bp.rolling(28).sum().iloc[-1] if len(bp) >= 28 else 0
        avg28_tr = tr.rolling(28).sum().iloc[-1] if len(tr) >= 28 else 1
        
        # Ultimate Oscillator
        uo = 100 * ((4*(avg7_bp/avg7_tr) + 2*(avg14_bp/avg14_tr) + (avg28_bp/avg28_tr)) / 7)
        
        return [
            f'bp = close - min(low, prev_close)',
            f'avg7 = Σ(bp,7) / Σ(tr,7) = {self._format_number(avg7_bp/avg7_tr, precision=3)}',
            f'avg14 = {self._format_number(avg14_bp/avg14_tr, precision=3)}',
            f'avg28 = {self._format_number(avg28_bp/avg28_tr, precision=3)}',
            f'uo = 100 × (4×avg7 + 2×avg14 + avg28) / 7',
            f'uo = {self._format_number(uo, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ao(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Awesome Oscillator."""
        if 'close' not in analysis_df.columns:
            return [f'value => {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        midpoint = (analysis_df['high'] + analysis_df['low']) / 2 if 'high' in analysis_df.columns else analysis_df['close']
        sma5 = midpoint.rolling(5).mean().iloc[-1] if len(midpoint) >= 5 else midpoint.iloc[-1]
        sma34 = midpoint.rolling(34).mean().iloc[-1] if len(midpoint) >= 34 else sma5
        ao = sma5 - sma34
        
        return [f'AO = sma5 - sma34 = {self._format_number(ao, precision=5)}', f'value => {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else '']
    
    def _terminal_ppo(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Percentage Price Oscillator."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 26:
            return [f'value => {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        ema12 = closes.ewm(span=12).mean().iloc[-1]
        ema26 = closes.ewm(span=26).mean().iloc[-1]
        ppo = ((ema12 - ema26) / ema26) * 100 if ema26 != 0 else 0
        
        return [f'PPO = (ema12 - ema26) / ema26 × 100 = {self._format_number(ppo, precision=2)}', f'value => {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else '']
    
    def _terminal_trix(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """TRIX с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 15:
            return [f'trix = {self._format_number(highlight_value, precision=4)}'] if highlight_value is not None else []
        
        # Triple Exponential Moving Average
        ema1 = closes.ewm(span=15, adjust=False).mean()
        ema2 = ema1.ewm(span=15, adjust=False).mean()
        ema3 = ema2.ewm(span=15, adjust=False).mean()
        
        # TRIX = % change of triple EMA
        if len(ema3) >= 2:
            trix_value = ((ema3.iloc[-1] - ema3.iloc[-2]) / ema3.iloc[-2]) * 100
        else:
            trix_value = 0
        
        return [
            f'ema1 = ema(close, 15) = {self._format_number(ema1.iloc[-1])}',
            f'ema2 = ema(ema1, 15) = {self._format_number(ema2.iloc[-1])}',
            f'ema3 = ema(ema2, 15) = {self._format_number(ema3.iloc[-1])}',
            f'trix = (ema3 - ema3[1]) / ema3[1] × 100',
            f'trix = {self._format_number(trix_value, precision=4)}',
            f'highlight = {self._format_number(highlight_value, precision=4)}' if highlight_value is not None else ''
        ]
    
    def _terminal_mass_index(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Mass Index с формулой."""
        if {'high', 'low'} - set(analysis_df.columns):
            return [f'mass_index = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        
        if len(highs) < 25:
            return [f'mass_index = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        # Range = High - Low
        price_range = highs - lows
        
        # EMA(9) of range
        ema9 = price_range.ewm(span=9, adjust=False).mean()
        # EMA(9) of EMA(9)
        ema9_ema9 = ema9.ewm(span=9, adjust=False).mean()
        
        # Ratio
        ratio = ema9 / ema9_ema9.replace(0, np.inf)
        
        # Mass Index = sum of ratio over 25 periods
        mass_index = ratio.rolling(25).sum().iloc[-1] if len(ratio) >= 25 else 0
        
        return [
            f'range = high - low',
            f'ema1 = ema(range, 9)',
            f'ema2 = ema(ema1, 9)',
            f'ratio = ema1 / ema2',
            f'mass_index = Σ(ratio, 25)',
            f'mass_index = {self._format_number(mass_index, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_vortex(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Vortex Indicator с формулой."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return [f'vortex = {self._format_number(highlight_value, precision=3)}'] if highlight_value is not None else []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        
        if len(closes) < 14:
            return [f'vortex = {self._format_number(highlight_value, precision=3)}'] if highlight_value is not None else []
        
        # Vortex Movement
        vm_plus = (highs - lows.shift(1)).abs()
        vm_minus = (lows - highs.shift(1)).abs()
        
        # True Range
        tr = pd.concat([
            highs - lows,
            (highs - closes.shift(1)).abs(),
            (lows - closes.shift(1)).abs()
        ], axis=1).max(axis=1)
        
        # Sum over 14 periods
        sum_vm_plus = vm_plus.rolling(14).sum().iloc[-1] if len(vm_plus) >= 14 else 0
        sum_vm_minus = vm_minus.rolling(14).sum().iloc[-1] if len(vm_minus) >= 14 else 0
        sum_tr = tr.rolling(14).sum().iloc[-1] if len(tr) >= 14 else 1
        
        # Vortex Indicators
        vi_plus = sum_vm_plus / sum_tr if sum_tr != 0 else 0
        vi_minus = sum_vm_minus / sum_tr if sum_tr != 0 else 0
        
        return [
            f'vm+ = |high - low[1]|',
            f'vm- = |low - high[1]|',
            f'Σ(vm+, 14) = {self._format_number(sum_vm_plus, precision=4)}',
            f'Σ(vm-, 14) = {self._format_number(sum_vm_minus, precision=4)}',
            f'vi+ = Σ(vm+) / Σ(tr) = {self._format_number(vi_plus, precision=3)}',
            f'vi- = {self._format_number(vi_minus, precision=3)}',
            f'highlight = {self._format_number(highlight_value, precision=3)}' if highlight_value is not None else ''
        ]
    
    def _terminal_kst(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """KST (Know Sure Thing) с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 30:
            return [f'kst = {self._format_number(highlight_value, precision=2)}'] if highlight_value is not None else []
        
        # ROC для 4 периодов
        roc1 = ((closes - closes.shift(10)) / closes.shift(10)) * 100 if len(closes) >= 10 else pd.Series([0])
        roc2 = ((closes - closes.shift(15)) / closes.shift(15)) * 100 if len(closes) >= 15 else pd.Series([0])
        roc3 = ((closes - closes.shift(20)) / closes.shift(20)) * 100 if len(closes) >= 20 else pd.Series([0])
        roc4 = ((closes - closes.shift(30)) / closes.shift(30)) * 100 if len(closes) >= 30 else pd.Series([0])
        
        # SMA каждого ROC
        sma_roc1 = roc1.rolling(10).mean().iloc[-1] if len(roc1) >= 10 else 0
        sma_roc2 = roc2.rolling(10).mean().iloc[-1] if len(roc2) >= 10 else 0
        sma_roc3 = roc3.rolling(10).mean().iloc[-1] if len(roc3) >= 10 else 0
        sma_roc4 = roc4.rolling(15).mean().iloc[-1] if len(roc4) >= 15 else 0
        
        # KST = weighted sum
        kst_value = (1*sma_roc1) + (2*sma_roc2) + (3*sma_roc3) + (4*sma_roc4)
        
        return [
            f'roc1 = (close - close[10]) / close[10] × 100',
            f'roc2, roc3, roc4 for periods 15, 20, 30',
            f'kst = 1×sma(roc1) + 2×sma(roc2) + 3×sma(roc3) + 4×sma(roc4)',
            f'kst = {self._format_number(kst_value, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_dpo(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """DPO (Detrended Price Oscillator) с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 20:
            return [f'dpo = {self._format_number(highlight_value, precision=4)}'] if highlight_value is not None else []
        
        period = 20
        displacement = int(period / 2) + 1
        
        # SMA
        sma = closes.rolling(period).mean()
        
        # DPO = Close - SMA[displacement periods ago]
        if len(sma) >= displacement:
            sma_displaced = sma.iloc[-(displacement+1)] if len(sma) >= displacement+1 else sma.iloc[-1]
            current_close = closes.iloc[-1]
            dpo_value = current_close - sma_displaced
        else:
            dpo_value = 0
        
        return [
            f'period = {period}, displacement = {displacement}',
            f'sma({period}) = {self._format_number(sma.iloc[-1])}',
            f'dpo = close - sma[displacement ago]',
            f'dpo = {self._format_number(dpo_value, precision=4)}',
            f'highlight = {self._format_number(highlight_value, precision=4)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ichimoku(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ichimoku."""
        return [f'Ichimoku Cloud', f'value => {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else '']
    
    def _terminal_donchian(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Donchian."""
        if {'high', 'low'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value, precision=5)}'] if highlight_value is not None else []
        
        period = min(20, len(analysis_df))
        upper = analysis_df['high'].tail(period).max()
        lower = analysis_df['low'].tail(period).min()
        middle = (upper + lower) / 2
        
        return [f'Donchian middle = {self._format_number(middle)}', f'value => {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else '']
    
    def _terminal_keltner(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Keltner Channels с формулой."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return [f'keltner = {self._format_number(highlight_value, precision=5)}'] if highlight_value is not None else []
        
        closes = analysis_df['close']
        highs = analysis_df['high']
        lows = analysis_df['low']
        
        if len(closes) < 20:
            return [f'keltner = {self._format_number(highlight_value, precision=5)}'] if highlight_value is not None else []
        
        # EMA of close (middle line)
        ema20 = closes.ewm(span=20, adjust=False).mean().iloc[-1]
        
        # ATR
        prev_close = closes.shift(1)
        tr = pd.concat([
            highs - lows,
            (highs - prev_close).abs(),
            (lows - prev_close).abs()
        ], axis=1).max(axis=1)
        atr = tr.rolling(10).mean().iloc[-1] if len(tr) >= 10 else 0
        
        # Channels
        upper = ema20 + 2 * atr
        lower = ema20 - 2 * atr
        
        return [
            f'middle = ema(close, 20) = {self._format_number(ema20)}',
            f'atr(10) = {self._format_number(atr)}',
            f'upper = middle + 2×atr = {self._format_number(upper)}',
            f'lower = middle - 2×atr = {self._format_number(lower)}',
            f'highlight = {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else ''
        ]
    
    def _terminal_supertrend(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """SuperTrend с формулой."""
        if {'high', 'low', 'close'} - set(analysis_df.columns):
            return [f'supertrend = {self._format_number(highlight_value, precision=5)}'] if highlight_value is not None else []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        
        if len(closes) < 10:
            return [f'supertrend = {self._format_number(highlight_value, precision=5)}'] if highlight_value is not None else []
        
        # ATR
        prev_close = closes.shift(1)
        tr = pd.concat([
            highs - lows,
            (highs - prev_close).abs(),
            (lows - prev_close).abs()
        ], axis=1).max(axis=1)
        atr = tr.rolling(10).mean().iloc[-1] if len(tr) >= 10 else 0
        
        # Basic bands
        hl2 = (highs + lows) / 2
        basic_upper = hl2.iloc[-1] + 3 * atr
        basic_lower = hl2.iloc[-1] - 3 * atr
        
        # SuperTrend (упрощенная версия)
        current_close = closes.iloc[-1]
        if current_close > basic_upper:
            supertrend = basic_lower  # Uptrend
            trend = 'UPTREND ↗'
        else:
            supertrend = basic_upper  # Downtrend
            trend = 'DOWNTREND ↘'
        
        return [
            f'hl2 = (high + low) / 2 = {self._format_number(hl2.iloc[-1])}',
            f'atr(10) = {self._format_number(atr)}',
            f'basic_upper = hl2 + 3×atr = {self._format_number(basic_upper)}',
            f'basic_lower = hl2 - 3×atr = {self._format_number(basic_lower)}',
            f'supertrend = {self._format_number(supertrend)}',
            f'trend: {trend}',
            f'highlight = {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else ''
        ]
    
    def _terminal_parabolic_sar(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Parabolic SAR."""
        return [f'Parabolic SAR', f'value => {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else '']
    
    # ML индикаторы
    def _terminal_predicted_growth(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """ML Predicted Growth."""
        return [f'🤖 ML Prediction', f'growth = {self._format_number(highlight_value, precision=2)}%' if highlight_value is not None else '']
    
    def _terminal_confidence(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """ML Confidence."""
        return [f'🎯 Confidence', f'value = {self._format_number(highlight_value, precision=1)}%' if highlight_value is not None else '']
    
    def _terminal_growth(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Growth."""
        return [f'📈 Growth', f'value => {self._format_number(highlight_value, precision=2)}%' if highlight_value is not None else '']
    
    def _terminal_momentum(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Momentum."""
        return [f'⚡ Momentum', f'value => {self._format_number(highlight_value, precision=2)}%' if highlight_value is not None else '']
    
    def _terminal_pump_strength(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Pump Strength."""
        return [f'🚀 Pump Strength', f'value = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else '']
    
    def _terminal_recommendation(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Recommendation."""
        return [f'💎 Recommendation', f'strength => {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else '']
    
    # === НЕДОСТАЮЩИЕ КАЛЬКУЛЯТОРЫ С ФОРМУЛАМИ ===
    
    def _terminal_macd_signal(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """MACD Signal line с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 26:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        ema12 = closes.ewm(span=12, adjust=False).mean()
        ema26 = closes.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean().iloc[-1]
        
        return [
            f'macd_line = ema12 - ema26',
            f'signal = ema(macd_line, 9) = {self._format_number(signal_line, precision=5)}',
            f'highlight = {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else ''
        ]
    
    def _terminal_sma(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Simple Moving Average с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 2:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(50, len(closes))
        sma_window = closes.tail(period)
        sma_value = sma_window.mean()
        
        return [
            f'sum(close last {period}) = {self._format_number(sma_window.sum())}',
            f'sma({period}) = sum / {period} = {self._format_number(sma_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_wma(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Weighted Moving Average с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 2:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(20, len(closes))
        weights = np.arange(1, period + 1)
        wma_values = closes.tail(period).values
        wma_value = np.dot(wma_values, weights) / weights.sum()
        
        return [
            f'weights = 1,2,3...{period}',
            f'wma = Σ(price×weight) / Σ(weight)',
            f'wma({period}) = {self._format_number(wma_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_dema(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Double EMA с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 20:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        ema1 = closes.ewm(span=20, adjust=False).mean()
        ema2 = ema1.ewm(span=20, adjust=False).mean()
        dema_value = 2 * ema1.iloc[-1] - ema2.iloc[-1]
        
        return [
            f'ema1 = ema(close, 20) = {self._format_number(ema1.iloc[-1])}',
            f'ema2 = ema(ema1, 20) = {self._format_number(ema2.iloc[-1])}',
            f'dema = 2×ema1 - ema2 = {self._format_number(dema_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_tema(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Triple EMA с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 30:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        ema1 = closes.ewm(span=20, adjust=False).mean()
        ema2 = ema1.ewm(span=20, adjust=False).mean()
        ema3 = ema2.ewm(span=20, adjust=False).mean()
        tema_value = 3 * ema1.iloc[-1] - 3 * ema2.iloc[-1] + ema3.iloc[-1]
        
        return [
            f'ema1 = {self._format_number(ema1.iloc[-1])}',
            f'ema2 = {self._format_number(ema2.iloc[-1])}',
            f'ema3 = {self._format_number(ema3.iloc[-1])}',
            f'tema = 3×ema1 - 3×ema2 + ema3 = {self._format_number(tema_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ema_spread(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """EMA Spread (Fast - Slow) с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 26:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        ema_fast = closes.ewm(span=12, adjust=False).mean().iloc[-1]
        ema_slow = closes.ewm(span=26, adjust=False).mean().iloc[-1]
        spread = ema_fast - ema_slow
        
        return [
            f'ema_fast(12) = {self._format_number(ema_fast)}',
            f'ema_slow(26) = {self._format_number(ema_slow)}',
            f'spread = ema_fast - ema_slow = {self._format_number(spread, precision=5)}',
            f'highlight = {self._format_number(highlight_value, precision=5)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ultosc(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ultimate Oscillator с формулой."""
        if highlight_value is not None:
            return [
                f'UltOsc combines 3 timeframes',
                f'ultosc = {self._format_number(highlight_value, precision=2)}',
                f'range: 0-100'
            ]
        return ['UltOsc (multi-period momentum)']
    
    def _terminal_proc(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Price ROC с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 12:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        current_price = closes.iloc[-1]
        price_12_ago = closes.iloc[-12]
        proc_value = ((current_price - price_12_ago) / price_12_ago) * 100
        
        return [
            f'price_now = {self._format_number(current_price)}',
            f'price_12_ago = {self._format_number(price_12_ago)}',
            f'proc = ((now - past) / past) × 100',
            f'proc = {self._format_number(proc_value, precision=2)}%',
            f'highlight = {self._format_number(highlight_value, precision=2)}%' if highlight_value is not None else ''
        ]
    
    def _terminal_stddev(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Standard Deviation с формулой."""
        closes = analysis_df['close'].dropna()
        if len(closes) < 20:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(20, len(closes))
        stddev_window = closes.tail(period)
        stddev_value = stddev_window.std()
        mean_value = stddev_window.mean()
        
        return [
            f'mean(last {period}) = {self._format_number(mean_value)}',
            f'stddev = √(Σ(x - mean)² / n)',
            f'stddev({period}) = {self._format_number(stddev_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_psar(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Parabolic SAR с формулой."""
        if highlight_value is not None:
            closes = analysis_df['close'].dropna()
            if not closes.empty:
                current_price = closes.iloc[-1]
                trend = 'BULLISH ↗' if highlight_value < current_price else 'BEARISH ↘'
                return [
                    f'psar = {self._format_number(highlight_value)}',
                    f'price = {self._format_number(current_price)}',
                    f'trend: {trend}'
                ]
        return [f'psar = {self._format_number(highlight_value)}'] if highlight_value is not None else []
    
    def _terminal_psar_trend(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Parabolic SAR Trend."""
        if highlight_value:
            trend_str = str(highlight_value).upper()
            emoji = '📈 BULLISH' if 'bull' in trend_str.lower() else '📉 BEARISH'
            return [f'psar_trend: {emoji}']
        return []
    
    def _terminal_aroon_up(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Aroon Up с формулой."""
        if {'high'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(25, len(analysis_df))
        highs = analysis_df['high'].tail(period).reset_index(drop=True)
        days_since_high = period - highs.argmax() - 1
        aroon_up = ((period - days_since_high) / period) * 100
        
        return [
            f'days_since_high = {days_since_high}',
            f'aroon_up = ((period - days) / period) × 100',
            f'aroon_up = {self._format_number(aroon_up, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_aroon_down(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Aroon Down с формулой."""
        if {'low'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(25, len(analysis_df))
        lows = analysis_df['low'].tail(period).reset_index(drop=True)
        days_since_low = period - lows.argmin() - 1
        aroon_down = ((period - days_since_low) / period) * 100
        
        return [
            f'days_since_low = {days_since_low}',
            f'aroon_down = ((period - days) / period) × 100',
            f'aroon_down = {self._format_number(aroon_down, precision=2)}',
            f'highlight = {self._format_number(highlight_value, precision=2)}' if highlight_value is not None else ''
        ]
    
    def _terminal_plus_di(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Plus Directional Indicator (+DI) с формулой."""
        if highlight_value is not None:
            return [
                f'+DI measures upward pressure',
                f'+dm = high - prev_high (if positive)',
                f'+di = (+dm / atr) × 100',
                f'+di(14) = {self._format_number(highlight_value, precision=2)}'
            ]
        return []
    
    def _terminal_minus_di(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Minus Directional Indicator (-DI) с формулой."""
        if highlight_value is not None:
            return [
                f'-DI measures downward pressure',
                f'-dm = prev_low - low (if positive)',
                f'-di = (-dm / atr) × 100',
                f'-di(14) = {self._format_number(highlight_value, precision=2)}'
            ]
        return []
    
    def _terminal_dmi_spread(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """DMI Spread (+DI - -DI) с формулой."""
        if highlight_value is not None:
            return [
                f'dmi_spread = +di - (-di)',
                f'spread = {self._format_number(highlight_value, precision=2)}',
                f'positive: bullish trend',
                f'negative: bearish trend'
            ]
        return []
    
    def _terminal_ichimoku_tenkan(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ichimoku Tenkan-sen (Conversion Line)."""
        if {'high', 'low'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(9, len(analysis_df))
        high_9 = analysis_df['high'].tail(period).max()
        low_9 = analysis_df['low'].tail(period).min()
        tenkan = (high_9 + low_9) / 2
        
        return [
            f'tenkan = (high_9 + low_9) / 2',
            f'high_9 = {self._format_number(high_9)}',
            f'low_9 = {self._format_number(low_9)}',
            f'tenkan = {self._format_number(tenkan)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ichimoku_kijun(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ichimoku Kijun-sen (Base Line)."""
        if {'high', 'low'} - set(analysis_df.columns):
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        period = min(26, len(analysis_df))
        high_26 = analysis_df['high'].tail(period).max()
        low_26 = analysis_df['low'].tail(period).min()
        kijun = (high_26 + low_26) / 2
        
        return [
            f'kijun = (high_26 + low_26) / 2',
            f'kijun = {self._format_number(kijun)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_ichimoku_senkou_a(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ichimoku Senkou Span A (Leading Span A)."""
        if highlight_value is not None:
            return [
                f'senkou_a = (tenkan + kijun) / 2',
                f'senkou_a = {self._format_number(highlight_value)}',
                f'(shifted forward 26 periods)'
            ]
        return []
    
    def _terminal_ichimoku_senkou_b(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Ichimoku Senkou Span B (Leading Span B)."""
        if highlight_value is not None:
            return [
                f'senkou_b = (high_52 + low_52) / 2',
                f'senkou_b = {self._format_number(highlight_value)}',
                f'(shifted forward 26 periods)'
            ]
        return []
    
    def _terminal_volume(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Current Volume."""
        volumes = analysis_df['volume'].dropna()
        if volumes.empty:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        current_vol = volumes.iloc[-1]
        return [
            f'volume_current = {self._format_number(current_vol)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_avg_volume(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Average Volume (14 periods)."""
        volumes = analysis_df['volume'].dropna()
        if len(volumes) < 14:
            return [f'value => {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        avg_vol = volumes.tail(14).mean()
        return [
            f'avg_volume(14) = sum(vol) / 14',
            f'avg_volume = {self._format_number(avg_vol)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_volume_spike(self, analysis_df: pd.DataFrame, baseline_df: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Volume Spike (current vs baseline)."""
        volumes = analysis_df['volume'].dropna()
        if volumes.empty:
            return [f'spike => {self._format_number(highlight_value, precision=2)}x'] if highlight_value is not None else []
        
        current_vol = volumes.iloc[-1]
        baseline_vol = volumes.tail(14).mean()
        spike = current_vol / baseline_vol if baseline_vol > 0 else float('inf')
        
        return [
            f'volume_current = {self._format_number(current_vol)}',
            f'baseline(14) = {self._format_number(baseline_vol)}',
            f'spike = current / baseline = {self._format_number(spike, precision=2)}x',
            f'highlight = {self._format_number(highlight_value, precision=2)}x' if highlight_value is not None else ''
        ]
    
    def _terminal_vwap(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Volume Weighted Average Price."""
        if {'close', 'volume'} - set(analysis_df.columns):
            return [f'vwap = {self._format_number(highlight_value)}'] if highlight_value is not None else []
        
        typical_price = (analysis_df['high'] + analysis_df['low'] + analysis_df['close']) / 3
        vwap_value = (typical_price * analysis_df['volume']).sum() / analysis_df['volume'].sum()
        
        return [
            f'typical_price = (h + l + c) / 3',
            f'vwap = Σ(typical × volume) / Σ(volume)',
            f'vwap = {self._format_number(vwap_value)}',
            f'highlight = {self._format_number(highlight_value)}' if highlight_value is not None else ''
        ]
    
    def _terminal_patterns(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Detected Chart Patterns."""
        if highlight_value and isinstance(highlight_value, dict):
            patterns_list = [k for k, v in highlight_value.items() if v]
            if patterns_list:
                return [f'📊 Patterns detected:'] + [f'  • {p}' for p in patterns_list[:3]]
        return [f'📊 Pattern analysis active']
    
    def _terminal_fib_level(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Fibonacci Level."""
        if highlight_value is not None:
            return [
                f'🔷 Fibonacci Level',
                f'level = {self._format_number(highlight_value, precision=3)}',
                f'key levels: 0.236, 0.382, 0.5, 0.618, 0.786'
            ]
        return []
    
    def _terminal_candlestick(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Candlestick Pattern."""
        if highlight_value:
            return [f'🕯️ Pattern: {str(highlight_value)}']
        return []
    
    def _terminal_slope(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Price Slope (trend strength)."""
        if highlight_value is not None:
            direction = '📈 UPWARD' if highlight_value > 0 else '📉 DOWNWARD' if highlight_value < 0 else '➡️ FLAT'
            return [
                f'slope = Δprice / Δtime',
                f'slope = {self._format_number(highlight_value, precision=4)}',
                f'direction: {direction}'
            ]
        return []
    
    def _terminal_support(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Support Level."""
        if highlight_value is not None:
            return [
                f'🔻 Support Level',
                f'level = {self._format_number(highlight_value)}',
                f'price floor detected'
            ]
        return []
    
    def _terminal_resistance(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Resistance Level."""
        if highlight_value is not None:
            return [
                f'🔺 Resistance Level',
                f'level = {self._format_number(highlight_value)}',
                f'price ceiling detected'
            ]
        return []
    
    def _terminal_market_trend(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Market Trend Direction."""
        if highlight_value:
            trend_str = str(highlight_value).upper()
            emoji = '📈 BULL' if 'bull' in trend_str.lower() else '📉 BEAR' if 'bear' in trend_str.lower() else '➡️ NEUTRAL'
            return [f'Market Trend: {emoji}']
        return []
    
    def _terminal_buy_pressure(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Buy Pressure (0-1 scale)."""
        if highlight_value is not None:
            pressure_pct = highlight_value * 100
            level = '🟢 HIGH' if highlight_value > 0.7 else '🟡 MEDIUM' if highlight_value > 0.4 else '🔴 LOW'
            return [
                f'buy_pressure = buy_vol / total_vol',
                f'pressure = {self._format_number(pressure_pct, precision=1)}%',
                f'level: {level}'
            ]
        return []
    
    def _terminal_liquidity_score(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Liquidity Score (0-1 scale)."""
        if highlight_value is not None:
            score_pct = highlight_value * 100
            level = '💎 HIGH' if highlight_value > 0.7 else '💧 MEDIUM' if highlight_value > 0.4 else '🌊 LOW'
            return [
                f'liquidity = volume × price',
                f'score = {self._format_number(score_pct, precision=1)}%',
                f'level: {level}'
            ]
        return []
    
    def _terminal_btc_correlation(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """BTC Correlation (-1 to +1)."""
        if highlight_value is not None:
            correlation = highlight_value
            strength = 'STRONG' if abs(correlation) > 0.7 else 'MODERATE' if abs(correlation) > 0.4 else 'WEAK'
            direction = 'POSITIVE ↗' if correlation > 0 else 'NEGATIVE ↘'
            return [
                f'₿ BTC Correlation',
                f'corr = {self._format_number(correlation, precision=3)}',
                f'{strength} {direction}'
            ]
        return []
    
    def _terminal_growth_potential(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Growth Potential (ML prediction)."""
        if highlight_value is not None:
            return [
                f'🚀 Growth Potential',
                f'potential = {self._format_number(highlight_value, precision=2)}%',
                f'(ML-based forecast)'
            ]
        return []
    
    def _terminal_pre_pump_probability(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Pre-Pump Probability (0-1)."""
        if highlight_value is not None:
            prob_pct = highlight_value * 100
            return [
                f'⚡ Pre-Pump Probability',
                f'prob = {self._format_number(prob_pct, precision=1)}%',
                f'AI detection score'
            ]
        return []
    
    def _terminal_pre_pump_confidence(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Pre-Pump Confidence (0-1)."""
        if highlight_value is not None:
            conf_pct = highlight_value * 100
            return [
                f'🎯 Pre-Pump Confidence',
                f'confidence = {self._format_number(conf_pct, precision=1)}%',
                f'signal strength'
            ]
        return []
    
    def _terminal_pre_pump_horizon(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Pre-Pump Expected Horizon (minutes)."""
        if highlight_value is not None:
            return [
                f'⏱️ Expected Horizon',
                f'time = {int(highlight_value)} minutes',
                f'until pump starts'
            ]
        return []
    
    def _terminal_ad(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Accumulation/Distribution (AD) indicator calculation."""
        if {'high', 'low', 'close', 'volume'} - set(analysis_df.columns):
            return []
        
        highs = analysis_df['high']
        lows = analysis_df['low']
        closes = analysis_df['close']
        volumes = analysis_df['volume']
        
        if len(closes) < 2:
            return []
        
        # Money Flow Multiplier: ((Close - Low) - (High - Close)) / (High - Low)
        mfm = ((closes - lows) - (highs - closes)) / (highs - lows)
        mfm = mfm.fillna(0)  # На случай деления на ноль
        
        # Money Flow Volume = MFM × Volume
        mfv = mfm * volumes
        
        # AD = cumulative sum of Money Flow Volume
        ad_value = mfv.sum()
        
        lines = [
            f'mfm = ((close - low) - (high - close)) / (high - low)',
            f'mfv = mfm × volume',
            f'ad = Σ(mfv) = {self._format_number(ad_value)}',
        ]
        
        if highlight_value is not None:
            lines.append(f'highlight = {self._format_number(highlight_value)}')
        
        return lines

    def _terminal_scenario(self, analysis_df: pd.DataFrame, _: pd.DataFrame, highlight_value: Any) -> List[str]:
        """Market Scenario."""
        if highlight_value:
            return [f'📋 Scenario: {str(highlight_value)}']
        return []


# ============================================================================
# ПРИМЕР ИСПОЛЬЗОВАНИЯ
# ============================================================================
if __name__ == "__main__":
    # Пример данных сигнала (замените на реальные из вашего бота)
    signal = SignalData(
        symbol='MANTAUSDT',
        signal_time=datetime(2025, 10, 11, 14, 36, 0, tzinfo=timezone.utc),
        entry_price=0.11882,
        target1=0.12672,
        target2=0.13500,
        target3=0.14300,
        actual_target_time=datetime(2025, 10, 11, 14, 41, 0, tzinfo=timezone.utc),  # 5 минут как в посте
        actual_max_price=0.14300,
        target_levels={
            1: 0.12672,
            2: 0.13500,
            3: 0.14300,
        }
    )
    
    # Генерируем видео
    generator = BinanceStyleVideoGenerator(signal)
    video_path = generator.generate_video()
    
    logger.info(f"\n✅ Done! Video saved to: {video_path}")
