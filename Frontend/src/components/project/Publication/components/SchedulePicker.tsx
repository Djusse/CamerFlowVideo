/**
 * Sélecteur de planification.
 *
 * Deux modes exclusifs : publication immédiate ou différée. En mode différé,
 * la date et l'heure sont saisies puis validées par `validateSchedule()` :
 * une date strictement future est planifiée, une date échue bascule en
 * publication immédiate (message d'information, sans blocage).
 */

import React from 'react';
import { Calendar, Clock, Send } from 'lucide-react';
import type { ScheduleMode, ScheduleValidation } from '../utils/schedule';

interface SchedulePickerProps {
    mode: ScheduleMode;
    onModeChange: (mode: ScheduleMode) => void;
    date: string;
    time: string;
    onDateChange: (value: string) => void;
    onTimeChange: (value: string) => void;
    /** Date minimale proposée dans le champ (`YYYY-MM-DD`). */
    minDate?: string;
    /** Résultat de la validation, affiché le cas échéant. */
    validation?: ScheduleValidation;
    /** Désactive l'édition pendant une publication. */
    disabled?: boolean;
}

const SchedulePicker: React.FC<SchedulePickerProps> = ({
    mode,
    onModeChange,
    date,
    time,
    onDateChange,
    onTimeChange,
    minDate,
    validation,
    disabled = false,
}) => {
    const optionClass = (isActive: boolean): string =>
        `flex flex-1 flex-col items-center justify-center gap-2 rounded-xl border p-4 transition-all ${isActive
            ? 'border-primary bg-primary/5'
            : 'border-gray-200 hover:bg-gray-50'
        } ${disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`;

    return (
        <section className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm lg:p-6">
            <h2 className="mb-5 text-base font-bold text-gray-900">Planification</h2>

            <div className="flex flex-col gap-3 sm:flex-row">
                <button
                    type="button"
                    onClick={() => onModeChange('NOW')}
                    disabled={disabled}
                    className={optionClass(mode === 'NOW')}
                >
                    <Send className={`h-5 w-5 ${mode === 'NOW' ? 'text-primary' : 'text-gray-400'}`} />
                    <span className={`text-sm font-semibold ${mode === 'NOW' ? 'text-primary' : 'text-gray-600'}`}>
                        Publier maintenant
                    </span>
                </button>
                <button
                    type="button"
                    onClick={() => onModeChange('LATER')}
                    disabled={disabled}
                    className={optionClass(mode === 'LATER')}
                >
                    <Calendar className={`h-5 w-5 ${mode === 'LATER' ? 'text-primary' : 'text-gray-400'}`} />
                    <span className={`text-sm font-semibold ${mode === 'LATER' ? 'text-primary' : 'text-gray-600'}`}>
                        Planifier plus tard
                    </span>
                </button>
            </div>

            {mode === 'LATER' && (
                <div className="mt-5 animate-fadeIn">
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <div>
                            <label
                                htmlFor="schedule-date"
                                className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-gray-500"
                            >
                                Date
                            </label>
                            <input
                                id="schedule-date"
                                type="date"
                                value={date}
                                min={minDate}
                                onChange={(event) => onDateChange(event.target.value)}
                                disabled={disabled}
                                className="w-full rounded-xl border border-gray-200 bg-gray-50/60 px-3.5 py-2.5 text-sm font-medium text-gray-900 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                            />
                        </div>
                        <div>
                            <label
                                htmlFor="schedule-time"
                                className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500"
                            >
                                <Clock className="h-3.5 w-3.5" />
                                Heure
                            </label>
                            <input
                                id="schedule-time"
                                type="time"
                                value={time}
                                onChange={(event) => onTimeChange(event.target.value)}
                                disabled={disabled}
                                className="w-full rounded-xl border border-gray-200 bg-gray-50/60 px-3.5 py-2.5 text-sm font-medium text-gray-900 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60"
                            />
                        </div>
                    </div>

                    {validation?.error && (
                        <p
                            className={`mt-3 rounded-lg px-3 py-2 text-xs font-medium ${validation.immediate
                                ? 'bg-blue-50 text-blue-700'
                                : 'bg-amber-50 text-amber-700'
                                }`}
                        >
                            {validation.error}
                        </p>
                    )}
                </div>
            )}
        </section>
    );
};

export default SchedulePicker;
